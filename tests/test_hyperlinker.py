"""
Unit tests for BlueprintHyperlinker:
Verifies native PDF /Link (LINK_GOTO) generation for:
1. Sheet Index jumping to exact drawing sheet pages.
2. Verified detail callouts jumping to target sheets & details.
3. Bidirectional back-links on detail titles jumping back to referring plan sheets.
"""

import pytest
import pymupdf
from src.models import (
    Sheet, Detail, Callout, SheetIndexItem, BoundingBox
)
from src.graph.networkx_store import NetworkXGraphStore
from src.markup.hyperlinker import BlueprintHyperlinker


@pytest.fixture
def mock_blueprint_environment():
    """Create a minimal 3-page PDF document and populated knowledge graph."""
    doc = pymupdf.open()
    # Page 0: Cover / Index (G-001)
    p0 = doc.new_page(width=612, height=792)
    p0.insert_text((50, 50), "DRAWING INDEX")
    p0.insert_text((50, 100), "A-101 FIRST FLOOR PLAN")
    p0.insert_text((50, 150), "A-501 WALL SECTIONS")

    # Page 1: Floor Plan (A-101)
    p1 = doc.new_page(width=612, height=792)
    p1.insert_text((50, 50), "FIRST FLOOR PLAN")
    p1.insert_text((100, 200), "1/A-501")

    # Page 2: Detail Sheet (A-501)
    p2 = doc.new_page(width=612, height=792)
    p2.insert_text((50, 50), "DETAILS")
    p2.insert_text((50, 100), "1/A-501 WALL SECTION")

    graph = NetworkXGraphStore()
    graph.add_sheet(Sheet(sheet_number="G-001", title="COVER & INDEX", page_index=0))
    graph.add_sheet(Sheet(sheet_number="A-101", title="FIRST FLOOR PLAN", page_index=1))
    graph.add_sheet(Sheet(sheet_number="A-501", title="DETAILS", page_index=2))

    # Sheet index items on Page 0
    bbox_index_a101 = BoundingBox(x0=50, y0=90, x1=200, y1=110)
    bbox_index_a501 = BoundingBox(x0=50, y0=140, x1=200, y1=160)
    graph.add_sheet_index_item(SheetIndexItem(sheet_number="A-101", title="FIRST FLOOR PLAN", page_index=0, bbox=bbox_index_a101))
    graph.add_sheet_index_item(SheetIndexItem(sheet_number="A-501", title="DETAILS", page_index=0, bbox=bbox_index_a501))

    # Detail 1 on Sheet A-501 (Page 2)
    bbox_detail_1 = BoundingBox(x0=50, y0=90, x1=250, y1=120)
    graph.add_detail(Detail(detail_number="1", sheet_number="A-501", title="WALL SECTION", page_index=2, bbox=bbox_detail_1))

    # Callout 1/A-501 on Sheet A-101 (Page 1)
    bbox_callout = BoundingBox(x0=100, y0=190, x1=150, y1=210)
    graph.add_callout(Callout(
        raw_text="1/A-501",
        source_sheet="A-101",
        target_detail="1",
        target_sheet="A-501",
        bbox=bbox_callout,
        page_index=1
    ))

    graph.link_entities()
    return doc, graph


def test_sheet_index_hyperlinks(mock_blueprint_environment):
    doc, graph = mock_blueprint_environment
    hyperlinker = BlueprintHyperlinker(doc, graph)

    index_links = hyperlinker.inject_sheet_index_links()
    assert index_links == 2

    # Check links on Page 0 (Cover / Index)
    p0_links = doc[0].get_links()
    assert len(p0_links) == 2

    # Link to A-101 should target page 1
    # Link to A-501 should target page 2
    target_pages = {lnk["page"] for lnk in p0_links}
    assert target_pages == {1, 2}
    for lnk in p0_links:
        assert lnk["kind"] == pymupdf.LINK_GOTO


def test_callout_hyperlinks(mock_blueprint_environment):
    doc, graph = mock_blueprint_environment
    hyperlinker = BlueprintHyperlinker(doc, graph)

    callout_links = hyperlinker.inject_callout_links()
    assert callout_links == 1

    # Check links on Page 1 (A-101 floor plan)
    p1_links = doc[1].get_links()
    assert len(p1_links) == 1
    callout_link = p1_links[0]
    assert callout_link["kind"] == pymupdf.LINK_GOTO
    assert callout_link["page"] == 2  # Targets detail sheet A-501 on page 2
    # Verify destination point matches detail coordinates
    assert callout_link["to"].x == 50
    assert callout_link["to"].y == 90


def test_bidirectional_back_links(mock_blueprint_environment):
    doc, graph = mock_blueprint_environment
    hyperlinker = BlueprintHyperlinker(doc, graph)

    back_links = hyperlinker.inject_bidirectional_back_links()
    assert back_links == 1

    # Check links on Page 2 (Detail 1 on A-501)
    p2_links = doc[2].get_links()
    assert len(p2_links) == 1
    back_link = p2_links[0]
    assert back_link["kind"] == pymupdf.LINK_GOTO
    assert back_link["page"] == 1  # Jumps back to floor plan A-101 on page 1
    assert back_link["to"].x == 100
    assert back_link["to"].y == 190


def test_inject_all_aggregate(mock_blueprint_environment):
    doc, graph = mock_blueprint_environment
    hyperlinker = BlueprintHyperlinker(doc, graph)

    stats = hyperlinker.inject_all()
    assert stats["index_links"] == 2
    assert stats["callout_links"] == 1
    assert stats["back_links"] == 1
    assert stats["total_links"] == 4
