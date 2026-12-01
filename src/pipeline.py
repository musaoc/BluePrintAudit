"""
End-to-End Audit Pipeline for BlueprintAudit AI.
Coordinates PDF parsing, Knowledge Graph hydration, QA/QC audits,
Bluebeam markup generation, and Gemini risk briefs.
"""

from datetime import datetime
from pathlib import Path
from typing import Tuple, Optional, Callable, List
import logging

from src.models import AuditReport
from src.parser import SpatialPDFParser, TableScheduleParser
from src.graph import get_graph_store, BaseGraphStore
from src.audit import AuditEngine
from src.markup import BluebeamMarkupAnnotator
from src.llm import GeminiClient
from src.config import OUTPUT_DIR

logger = logging.getLogger(__name__)


class BlueprintAuditPipeline:
    """
    Unified pipeline executing document AI, knowledge graph audits, and markup generation.
    Supports granular real-time execution callbacks for live UI trace viewing.
    """

    def __init__(self, graph_backend: Optional[str] = None, gemini_api_key: Optional[str] = None):
        self.graph_backend = graph_backend or "networkx"
        self.graph_store: BaseGraphStore = get_graph_store(graph_backend)
        self.llm_client: GeminiClient = GeminiClient(api_key=gemini_api_key)
        self.audit_engine: AuditEngine = AuditEngine(self.graph_store, self.llm_client)
        self.log_callbacks: List[Callable[[str], None]] = []

    def add_log_callback(self, callback: Callable[[str], None]) -> None:
        """Register a callback for live log tracing."""
        self.log_callbacks.append(callback)
        self.audit_engine.add_log_callback(callback)
        if self.llm_client:
            self.llm_client.add_log_callback(callback)

    def _log(self, msg: str, tag: str = "Pipeline") -> None:
        """Emit formatted log message to stdout and callbacks."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        formatted = f"[{timestamp}] [{tag}] {msg}"
        try:
            print(formatted)
        except Exception:
            try:
                print(formatted.encode("ascii", "replace").decode("ascii"))
            except Exception:
                pass
        for cb in self.log_callbacks:
            try:
                cb(formatted)
            except Exception:
                pass

    def process(self, pdf_path: str, output_pdf_name: str = "markedup_audit_findings.pdf") -> Tuple[AuditReport, BaseGraphStore, str]:
        """
        Run end-to-end audit on target PDF drawing set with verbose live tracing.
        """
        pdf_file = Path(pdf_path)
        if not pdf_file.exists():
            raise FileNotFoundError(f"Drawing set PDF not found: {pdf_path}")

        self._log(f"Initiating Document AI parsing on: {pdf_file.name}", "Document AI")

        # Step 1: Spatial Entities
        self._log("Step 1/5: Extracting spatial CAD entities (title blocks, callouts, door tags, keynotes)...", "Spatial Parser")
        spatial_parser = SpatialPDFParser(str(pdf_file))
        spatial_data = spatial_parser.parse_all()
        spatial_parser.close()
        self._log(
            f"Extracted {len(spatial_data['sheets'])} sheet(s), {len(spatial_data['details'])} detail(s), "
            f"{len(spatial_data['callouts'])} callout(s), {len(spatial_data['door_tags'])} door tag(s), "
            f"{len(spatial_data['keynotes'])} keynote(s).",
            "Spatial Parser"
        )

        # Step 2: Tabular Schedules
        self._log("Step 2/5: Extracting tabular schedules and master sheet index...", "Schedule Parser")
        table_parser = TableScheduleParser(str(pdf_file), self.llm_client)
        table_data = table_parser.parse_tables()
        self._log(
            f"Extracted {len(table_data['sheet_index'])} master sheet index item(s), "
            f"{len(table_data['door_schedule'])} door schedule item(s).",
            "Schedule Parser"
        )

        # Step 3: Hydrate Knowledge Graph
        self._log(f"Step 3/5: Hydrating Knowledge Graph store ({self.graph_backend.upper()})...", "Knowledge Graph")
        for sheet in spatial_data["sheets"]:
            self.graph_store.add_sheet(sheet)

        for detail in spatial_data["details"]:
            self.graph_store.add_detail(detail)

        for callout in spatial_data["callouts"]:
            self.graph_store.add_callout(callout)

        for door_tag in spatial_data["door_tags"]:
            self.graph_store.add_door_tag(door_tag)

        for keynote in spatial_data["keynotes"]:
            self.graph_store.add_keynote(keynote)

        for legend_item in spatial_data["legend_items"]:
            self.graph_store.add_legend_item(legend_item)

        for index_item in table_data["sheet_index"]:
            self.graph_store.add_sheet_index_item(index_item)

        for schedule_item in table_data["door_schedule"]:
            self.graph_store.add_door_schedule_item(schedule_item)

        summary = self.graph_store.get_summary()
        self._log(f"Graph Hydrated: {summary.get('total_nodes', 0)} nodes, {summary.get('total_edges', 0)} edges.", "Knowledge Graph")

        # Step 4: QA/QC Rules
        self._log("Step 4/5: Running ConTech QA/QC Graph Verification Rules...", "Audit Engine")
        report = self.audit_engine.run_audit(project_name=pdf_file.stem)

        # Step 5: Bluebeam Annotations & Interactive Hyperlinks
        self._log("Step 5/5: Generating interactive hyperlinks & Bluebeam Revu-compliant badges...", "Annotator")
        output_pdf_path = OUTPUT_DIR / output_pdf_name
        annotator = BluebeamMarkupAnnotator(str(pdf_file))
        annotated_path = annotator.annotate(
            report=report,
            output_pdf_path=str(output_pdf_path),
            graph_store=self.graph_store,
            stamp_positive_verification=True
        )
        self._log(f"Marked-up drawing successfully generated: {Path(annotated_path).name}", "Annotator")

        self._log(f"Audit Pipeline Complete: {len(report.findings)} QA/QC issues flagged.", "Status")
        return report, self.graph_store, annotated_path
