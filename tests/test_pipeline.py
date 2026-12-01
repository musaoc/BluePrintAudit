"""
End-to-end integration tests for BlueprintAudit AI pipeline.
"""

from pathlib import Path
import pytest
import pymupdf

from src.generator import SyntheticDrawingGenerator
from src.pipeline import BlueprintAuditPipeline
from src.config import OUTPUT_DIR


def test_full_synthetic_audit_pipeline():
    # 1. Generate CAD drawing set
    test_pdf_path = OUTPUT_DIR / "test_cad_drawing_set.pdf"
    generator = SyntheticDrawingGenerator(str(test_pdf_path))
    generated_file = generator.generate()
    assert Path(generated_file).exists()

    # 2. Run Audit Pipeline
    pipeline = BlueprintAuditPipeline(graph_backend="networkx")
    report, graph_store, markedup_pdf_path = pipeline.process(
        pdf_path=generated_file,
        output_pdf_name="test_markedup_output.pdf"
    )

    # 3. Verify Findings
    assert report.total_sheets == 4
    assert report.summary["errors"] > 0
    assert report.summary["dead_end_callouts"] >= 2  # 3/A-501 and 2/A-502
    assert report.summary["door_schedule_mismatches"] >= 1  # Door 105 or 103
    assert report.summary["keynote_orphans"] >= 1  # Keynote 09.20

    # 4. Verify Bluebeam-ready marked up PDF
    assert Path(markedup_pdf_path).exists()
    doc = pymupdf.open(markedup_pdf_path)
    assert len(doc) == 4

    # Check that annotations were actually added to Page 2 (Sheet A-101)
    page_2 = doc[1]
    annots = list(page_2.annots())
    assert len(annots) > 0
    doc.close()
