"""
Unit tests for ConTech QA/QC audit rules and Knowledge Graph queries.
"""

import pytest
from src.models import (
    Sheet, Detail, Callout, DoorTag, DoorScheduleItem,
    Keynote, LegendItem, SheetIndexItem, BoundingBox
)
from src.graph.networkx_store import NetworkXGraphStore
from src.audit.rules import AuditRules
from src.audit.engine import AuditEngine


@pytest.fixture
def empty_graph():
    return NetworkXGraphStore()


def test_dead_end_callout_detection(empty_graph):
    # Setup: Sheet A-101 has callout 1/A-501 (valid) and 3/A-501 (broken: detail 3 doesn't exist)
    # and 2/A-502 (broken: sheet A-502 doesn't exist)
    graph = empty_graph
    graph.add_sheet(Sheet(sheet_number="A-101", title="PLAN", page_index=0))
    graph.add_sheet(Sheet(sheet_number="A-501", title="DETAILS", page_index=1))

    # Add only detail 1 on A-501
    graph.add_detail(Detail(detail_number="1", sheet_number="A-501", title="WALL SECTION"))

    # Add 3 callouts from A-101
    bbox = BoundingBox(x0=10, y0=10, x1=50, y1=30)
    graph.add_callout(Callout(raw_text="1/A-501", source_sheet="A-101", target_detail="1", target_sheet="A-501", bbox=bbox, page_index=0))
    graph.add_callout(Callout(raw_text="3/A-501", source_sheet="A-101", target_detail="3", target_sheet="A-501", bbox=bbox, page_index=0))
    graph.add_callout(Callout(raw_text="2/A-502", source_sheet="A-101", target_detail="2", target_sheet="A-502", bbox=bbox, page_index=0))

    graph.link_entities()

    findings = AuditRules.audit_dead_end_callouts(graph)
    assert len(findings) == 2

    # Verify granular classification: REFERENCE_MISSING vs INCORRECT_REFERENCE_DETAIL
    missing_sheet = [f for f in findings if f.category.value == "REFERENCE_MISSING"]
    missing_detail = [f for f in findings if f.category.value == "INCORRECT_REFERENCE_DETAIL"]
    assert len(missing_sheet) == 1
    assert "A-502" in missing_sheet[0].message
    assert len(missing_detail) == 1
    assert "Detail '3'" in missing_detail[0].message


def test_door_schedule_reconciliation(empty_graph):
    graph = empty_graph
    graph.add_sheet(Sheet(sheet_number="A-101", title="PLAN", page_index=0))

    bbox = BoundingBox(x0=10, y0=10, x1=50, y1=30)
    # Doors tagged on plan
    graph.add_door_tag(DoorTag(tag_id="101", sheet_number="A-101", bbox=bbox, page_index=0))
    graph.add_door_tag(DoorTag(tag_id="105", sheet_number="A-101", bbox=bbox, page_index=0))  # missing from schedule

    # Doors in schedule
    graph.add_door_schedule_item(DoorScheduleItem(door_number="101", sheet_number="A-601", width="3'-0\"", height="7'-0\""))
    graph.add_door_schedule_item(DoorScheduleItem(door_number="102", sheet_number="A-601", width="3'-0\"", height="7'-0\""))  # unplaced on plan

    graph.link_entities()

    findings = AuditRules.audit_door_schedules(graph)
    assert len(findings) == 2

    # Should have 1 error for unscheduled door 105, 1 warning for unplaced door 102
    assert any(f.id.startswith("ERR-DOOR") and "105" in f.message for f in findings)
    assert any(f.id.startswith("WARN-DOOR") and "102" in f.message for f in findings)


def test_orphaned_keynote_detection(empty_graph):
    graph = empty_graph
    graph.add_sheet(Sheet(sheet_number="A-101", title="PLAN", page_index=0))

    bbox = BoundingBox(x0=10, y0=10, x1=50, y1=30)
    # Valid keynote in legend
    graph.add_keynote(Keynote(code="08.10", sheet_number="A-101", bbox=bbox, page_index=0))
    graph.add_legend_item(LegendItem(code="08.10", sheet_number="A-101", description="HOLLOW METAL DOOR"))

    # Orphaned keynote
    graph.add_keynote(Keynote(code="09.20", sheet_number="A-101", bbox=bbox, page_index=0))

    graph.link_entities()

    findings = AuditRules.audit_orphaned_keynotes(graph)
    assert len(findings) == 1
    assert "09.20" in findings[0].message


def test_sheet_index_compliance(empty_graph):
    graph = empty_graph
    # Drawings in set: G-001, A-101, A-501
    graph.add_sheet(Sheet(sheet_number="G-001", title="COVER", revision="0", page_index=0))
    graph.add_sheet(Sheet(sheet_number="A-101", title="PLAN", revision="0", page_index=1))
    graph.add_sheet(Sheet(sheet_number="A-501", title="DETAILS", revision="0", page_index=2))

    # Sheet index lists: G-001, A-101, and missing sheet A-103
    # Notice: A-501 is unindexed
    graph.add_sheet_index_item(SheetIndexItem(sheet_number="G-001", title="COVER", revision="0"))
    graph.add_sheet_index_item(SheetIndexItem(sheet_number="A-101", title="PLAN", revision="0"))
    graph.add_sheet_index_item(SheetIndexItem(sheet_number="A-103", title="SECOND FLOOR", revision="0"))

    graph.link_entities()

    findings = AuditRules.audit_sheet_index(graph)
    assert len(findings) == 2

    # Should detect unindexed sheet A-501 and missing sheet A-103
    messages = [f.message for f in findings]
    assert any("A-501" in m for m in messages)
    assert any("A-103" in m for m in messages)


def test_keynote_reconciliation_bidirectional(empty_graph):
    graph = empty_graph
    graph.add_sheet(Sheet(sheet_number="A-101", title="FLOOR PLAN", page_index=0))

    bbox = BoundingBox(x0=10, y0=10, x1=50, y1=30)
    # 1. Used keynote (present on plan and defined in legend)
    graph.add_keynote(Keynote(code="01", sheet_number="A-101", bbox=bbox, page_index=0))
    graph.add_legend_item(LegendItem(code="01", sheet_number="A-101", description="CONCRETE SLAB", bbox=bbox, page_index=0))

    # 2. Keynote missing from legend (present on plan but not defined)
    graph.add_keynote(Keynote(code="99", sheet_number="A-101", bbox=bbox, page_index=0))

    # 3. Keynote unused (defined in legend but never placed on plan)
    graph.add_legend_item(LegendItem(code="02", sheet_number="A-101", description="MASONRY VENEER", bbox=bbox, page_index=0))

    graph.link_entities()

    findings = AuditRules.audit_keynote_reconciliation(graph)
    assert len(findings) == 2

    # Should have 1 KEYNOTE_MISSING_FROM_LEGEND (Error) and 1 KEYNOTE_UNUSED (Warning)
    missing = [f for f in findings if f.category.value == "KEYNOTE_MISSING_FROM_LEGEND"]
    unused = [f for f in findings if f.category.value == "KEYNOTE_UNUSED"]

    assert len(missing) == 1
    assert "99" in missing[0].message
    assert missing[0].severity.value == "ERROR"

    assert len(unused) == 1
    assert "02" in unused[0].message
    assert unused[0].severity.value == "WARNING"

