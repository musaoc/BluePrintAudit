"""
Integration tests for LangGraph Agentic Workflow in BlueprintAudit AI.
"""

from pathlib import Path
import pytest
import pymupdf

from src.generator import SyntheticDrawingGenerator
from src.agent import (
    build_audit_graph,
    LangGraphAuditPipeline,
    AuditAgentTools,
)
from src.config import OUTPUT_DIR


def test_langgraph_tools():
    # Test AIA RFI Drafting Tool
    discrepancy = {
        "sheet_number": "A-101",
        "category": "REFERENCE_MISSING",
        "message": "Detail 3/A-501 referenced on A-101 does not exist.",
        "suggested_fix": "Add missing section detail or update reference bubble.",
        "details": {"target_sheet": "A-501", "target_detail": "3"}
    }
    rfi = AuditAgentTools.draft_aia_g716_rfi(discrepancy, project_name="Hospital Expansion", rfi_index=1)
    assert rfi["rfi_number"] == "RFI-001"
    assert "A-101" in rfi["subject"]
    assert "AIA_G716" in rfi["status"]
    assert "Hospital Expansion" in rfi["body"]

    # Test Regex Disambiguation Tool
    res = AuditAgentTools.disambiguate_fuzzy_callout("DETAIL 4 / A-501 (SIM)", candidate_sheets=["A-501", "A-502"])
    assert res["target_detail"] == "4"
    assert res["target_sheet"] == "A-501"


def test_build_audit_graph_compiles():
    graph = build_audit_graph()
    assert graph is not None
    # LangGraph compiled graph has nodes
    assert hasattr(graph, "nodes")


def test_langgraph_pipeline_process():
    # 1. Generate CAD drawing set
    test_pdf_path = OUTPUT_DIR / "test_cad_drawing_set_langgraph.pdf"
    generator = SyntheticDrawingGenerator(str(test_pdf_path))
    generated_file = generator.generate()
    assert Path(generated_file).exists()

    # 2. Run LangGraph Pipeline
    pipeline = LangGraphAuditPipeline(graph_backend="networkx")
    report, graph_store, markedup_pdf_path = pipeline.process(
        pdf_path=generated_file,
        output_pdf_name="test_markedup_langgraph_output.pdf",
        thread_id="test_thread_01"
    )

    # 3. Verify Findings
    assert report.total_sheets == 4
    assert report.summary["errors"] > 0
    assert report.summary["dead_end_callouts"] >= 2
    assert Path(markedup_pdf_path).exists()

    # 4. Verify Bluebeam Annotations on Page 2 (Sheet A-101)
    doc = pymupdf.open(markedup_pdf_path)
    assert len(doc) == 4
    page_2 = doc[1]
    annots = list(page_2.annots())
    assert len(annots) > 0
    doc.close()


def test_langgraph_streaming():
    test_pdf_path = OUTPUT_DIR / "test_cad_drawing_set_langgraph.pdf"
    if not test_pdf_path.exists():
        generator = SyntheticDrawingGenerator(str(test_pdf_path))
        generator.generate()

    pipeline = LangGraphAuditPipeline(graph_backend="networkx")
    nodes_executed = []
    for step in pipeline.stream_steps(str(test_pdf_path), output_pdf_name="stream_test.pdf"):
        for node_name in step.keys():
            nodes_executed.append(node_name)

    assert "parse_documents" in nodes_executed
    assert "hydrate_knowledge_graph" in nodes_executed
    assert "deterministic_rules" in nodes_executed
    assert "evaluate_ambiguity" in nodes_executed
    assert "markup_generation" in nodes_executed
    assert "executive_brief" in nodes_executed
