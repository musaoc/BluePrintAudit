"""
LangGraph Nodes for BlueprintAudit AI Agentic Workflow.
Each node takes an AuditGraphState and returns serializable state updates,
logging granular events for real-time observability.
"""

from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

from src.agent.state import AuditGraphState
from src.agent.tools import AuditAgentTools
from src.agent.registry import (
    register_graph_store,
    get_stored_graph,
    register_audit_report,
    get_stored_report,
)
from src.parser import SpatialPDFParser, TableScheduleParser
from src.graph import get_graph_store
from src.audit import AuditEngine
from src.markup import BluebeamMarkupAnnotator
from src.llm import GeminiClient
from src.config import OUTPUT_DIR


def _format_log(msg: str, tag: str = "LangGraph") -> str:
    timestamp = datetime.now().strftime("%H:%M:%S")
    return f"[{timestamp}] [{tag}] {msg}"


def parse_documents_node(state: AuditGraphState) -> Dict[str, Any]:
    """
    Node 1: Extract spatial CAD geometry and tabular schedules from drawing PDF.
    """
    pdf_path = state["pdf_path"]
    logs: List[str] = list(state.get("logs", []))
    logs.append(_format_log(f"Starting Document AI Parsing on: {Path(pdf_path).name}", "Parser Node"))

    # Spatial parsing
    spatial_parser = SpatialPDFParser(pdf_path)
    spatial_data = spatial_parser.parse_all()
    spatial_parser.close()
    logs.append(_format_log(
        f"Spatial Parser extracted {len(spatial_data['sheets'])} sheet(s), "
        f"{len(spatial_data['details'])} detail(s), {len(spatial_data['callouts'])} callout(s), "
        f"{len(spatial_data['door_tags'])} door tag(s), {len(spatial_data['keynotes'])} keynote(s).",
        "Parser Node"
    ))

    # Tabular parsing
    llm_client = GeminiClient()
    table_parser = TableScheduleParser(pdf_path, llm_client)
    table_data = table_parser.parse_tables()
    logs.append(_format_log(
        f"Schedule Parser extracted {len(table_data['sheet_index'])} index item(s), "
        f"{len(table_data['door_schedule'])} door schedule item(s).",
        "Parser Node"
    ))

    return {
        "spatial_data": spatial_data,
        "table_data": table_data,
        "current_node": "parse_documents",
        "logs": logs,
    }


def hydrate_knowledge_graph_node(state: AuditGraphState) -> Dict[str, Any]:
    """
    Node 2: Hydrate NetworkX or Neo4j Property Knowledge Graph with extracted entities.
    Registers the store in the runtime context registry to maintain msgpack serializability.
    """
    graph_backend = state.get("graph_backend", "networkx")
    graph_store = get_graph_store(graph_backend)
    spatial_data = state["spatial_data"]
    table_data = state["table_data"]
    logs: List[str] = list(state.get("logs", []))

    logs.append(_format_log(f"Hydrating Property Knowledge Graph ({graph_backend.upper()})...", "KG Node"))

    for sheet in spatial_data.get("sheets", []):
        graph_store.add_sheet(sheet)

    for detail in spatial_data.get("details", []):
        graph_store.add_detail(detail)

    for callout in spatial_data.get("callouts", []):
        graph_store.add_callout(callout)

    for door_tag in spatial_data.get("door_tags", []):
        graph_store.add_door_tag(door_tag)

    for keynote in spatial_data.get("keynotes", []):
        graph_store.add_keynote(keynote)

    for legend_item in spatial_data.get("legend_items", []):
        graph_store.add_legend_item(legend_item)

    for index_item in table_data.get("sheet_index", []):
        graph_store.add_sheet_index_item(index_item)

    for schedule_item in table_data.get("door_schedule", []):
        graph_store.add_door_schedule_item(schedule_item)

    # Link graph entities
    graph_store.link_entities()
    summary = graph_store.get_summary()
    graph_store_id = register_graph_store(graph_store)

    logs.append(_format_log(
        f"Knowledge Graph ready: {summary.get('total_nodes', 0)} nodes, {summary.get('total_edges', 0)} edges.",
        "KG Node"
    ))

    return {
        "graph_store_id": graph_store_id,
        "graph_summary": summary,
        "current_node": "hydrate_knowledge_graph",
        "logs": logs,
    }


def deterministic_rules_node(state: AuditGraphState) -> Dict[str, Any]:
    """
    Node 3: Execute deterministic ConTech QA/QC set-algebra verification rules.
    """
    graph_store_id = state["graph_store_id"]
    graph_store = get_stored_graph(graph_store_id)
    if not graph_store:
        raise RuntimeError(f"Knowledge Graph store not found for ID: {graph_store_id}")

    project_name = state.get("project_name", "Drawing Audit Set")
    logs: List[str] = list(state.get("logs", []))

    logs.append(_format_log("Executing Deterministic Verification Rules...", "Rules Node"))
    llm_client = GeminiClient()
    engine = AuditEngine(graph_store, llm_client)
    report = engine.run_audit(project_name=project_name)

    verified_callouts = graph_store.find_verified_callouts()
    verified_count = len(verified_callouts)

    report_id = register_audit_report(report)

    # Filter critical issues (dead end callouts, missing sheets, schedule discrepancies)
    critical_discrepancies = [
        {
            "id": f.id,
            "category": f.category.value,
            "severity": f.severity.value,
            "sheet_number": f.sheet_number,
            "page_index": f.page_index,
            "message": f.message,
            "details": f.details,
            "suggested_fix": f.suggested_fix,
        }
        for f in report.findings
        if f.severity.value in ["ERROR", "WARNING"]
    ]

    logs.append(_format_log(
        f"Rules Engine completed: {len(report.findings)} issues flagged, {verified_count} verified callouts.",
        "Rules Node"
    ))

    return {
        "audit_report_id": report_id,
        "findings_count": len(report.findings),
        "findings_summary": report.summary,
        "verified_callouts_count": verified_count,
        "ambiguous_callouts": critical_discrepancies,
        "current_node": "deterministic_rules",
        "logs": logs,
    }


def evaluate_ambiguity_node(state: AuditGraphState) -> Dict[str, Any]:
    """
    Node 4: Inspect findings to branch between direct markup or agentic multi-step reasoning.
    """
    ambiguous_items = state.get("ambiguous_callouts", [])
    logs: List[str] = list(state.get("logs", []))

    logs.append(_format_log(
        f"Evaluator Node: {len(ambiguous_items)} high-liability discrepancies analyzed for agentic RFI synthesis.",
        "Evaluator Node"
    ))

    return {
        "current_node": "evaluate_ambiguity",
        "logs": logs,
    }


def agentic_reasoning_node(state: AuditGraphState) -> Dict[str, Any]:
    """
    Node 5: Multi-Step Reasoning Agent with Tool Use.
    Synthesizes formal AIA Document G716 RFIs and provides root-cause impact analysis.
    """
    ambiguous_items = state.get("ambiguous_callouts", [])
    project_name = state.get("project_name", "Drawing Audit Set")
    logs: List[str] = list(state.get("logs", []))

    logs.append(_format_log(
        f"Agentic Reasoning Node activated: Running multi-step tool calls on {len(ambiguous_items)} critical items...",
        "Agent Node"
    ))

    rfi_drafts: List[Dict[str, Any]] = []
    for idx, item in enumerate(ambiguous_items[:10], start=1):
        # Tool Call: Draft formal AIA G716 RFI
        rfi = AuditAgentTools.draft_aia_g716_rfi(item, project_name=project_name, rfi_index=idx)
        rfi_drafts.append(rfi)
        logs.append(_format_log(
            f"-> [Tool Use: draft_aia_g716_rfi] Generated {rfi['rfi_number']}: {rfi['subject'][:60]}...",
            "Agent Node"
        ))

    logs.append(_format_log(
        f"Agent synthesized {len(rfi_drafts)} formal AIA Document G716 RFIs.",
        "Agent Node"
    ))

    return {
        "rfi_drafts": rfi_drafts,
        "current_node": "agentic_reasoning",
        "logs": logs,
    }


def markup_generation_node(state: AuditGraphState) -> Dict[str, Any]:
    """
    Node 6: Generate Bluebeam Revu-compliant annotations and native /Link GoTo hyperlinks.
    """
    pdf_path = state["pdf_path"]
    output_pdf_name = state.get("output_pdf_name", "markedup_audit_findings.pdf")
    output_pdf_path = str(OUTPUT_DIR / output_pdf_name)

    report_id = state["audit_report_id"]
    report = get_stored_report(report_id)
    if not report:
        raise RuntimeError(f"AuditReport not found for ID: {report_id}")

    graph_store_id = state["graph_store_id"]
    graph_store = get_stored_graph(graph_store_id)
    if not graph_store:
        raise RuntimeError(f"Knowledge Graph not found for ID: {graph_store_id}")

    logs: List[str] = list(state.get("logs", []))
    logs.append(_format_log("Generating Bluebeam Revu-compliant annotations & native /Link jumps...", "Markup Node"))

    annotator = BluebeamMarkupAnnotator(pdf_path)
    annotated_path = annotator.annotate(
        report=report,
        output_pdf_path=output_pdf_path,
        graph_store=graph_store,
        stamp_positive_verification=True
    )

    logs.append(_format_log(f"Marked-up drawing exported: {Path(annotated_path).name}", "Markup Node"))

    return {
        "output_pdf_path": annotated_path,
        "current_node": "markup_generation",
        "logs": logs,
    }


def executive_brief_node(state: AuditGraphState) -> Dict[str, Any]:
    """
    Node 7: Synthesize executive risk assessment brief for project leadership.
    """
    report_id = state["audit_report_id"]
    report = get_stored_report(report_id)

    graph_store_id = state["graph_store_id"]
    graph_store = get_stored_graph(graph_store_id)

    logs: List[str] = list(state.get("logs", []))
    logs.append(_format_log("Synthesizing Executive Risk Assessment...", "Brief Node"))

    llm_client = GeminiClient()
    engine = AuditEngine(graph_store, llm_client)
    summary = engine.generate_executive_summary(report)

    logs.append(_format_log("Executive Risk Assessment complete. Audit workflow finished.", "Brief Node"))

    return {
        "executive_summary": summary,
        "status": "COMPLETED",
        "current_node": "executive_brief",
        "logs": logs,
    }
