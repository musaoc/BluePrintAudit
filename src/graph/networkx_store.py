"""
In-memory Property Knowledge Graph implementation using NetworkX.
Provides fast, zero-dependency local graph traversal and cross-reference auditing.
"""

from typing import List, Dict, Any, Tuple, Optional
import networkx as nx

from src.models import (
    Sheet, Detail, Callout, Keynote, LegendItem, SheetIndexItem,
    DoorTag, DoorScheduleItem
)
from src.graph.base import BaseGraphStore


class NetworkXGraphStore(BaseGraphStore):
    """
    In-memory graph database storing construction entities as nodes
    and cross-sheet relationships as directed edges.
    """

    def __init__(self):
        self.graph = nx.MultiDiGraph()
        self.sheets: Dict[str, Sheet] = {}
        self.details: Dict[Tuple[str, str], Detail] = {}  # (sheet_number, detail_number)
        self.callouts: List[Callout] = []
        self.door_tags: List[DoorTag] = []
        self.door_schedule: Dict[str, DoorScheduleItem] = {}  # door_number -> item
        self.keynotes: List[Keynote] = []
        self.legend_items: Dict[Tuple[str, str], LegendItem] = {}  # (sheet_number, code)
        self.sheet_index: Dict[str, SheetIndexItem] = {}  # sheet_number -> item

    def add_sheet(self, sheet: Sheet) -> None:
        self.sheets[sheet.sheet_number] = sheet
        node_id = f"sheet:{sheet.sheet_number}"
        self.graph.add_node(
            node_id,
            label="Sheet",
            sheet_number=sheet.sheet_number,
            title=sheet.title,
            revision=sheet.revision,
            page_index=sheet.page_index,
            discipline=sheet.discipline,
        )

    def add_detail(self, detail: Detail) -> None:
        key = (detail.sheet_number, detail.detail_number)
        self.details[key] = detail
        node_id = f"detail:{detail.sheet_number}:{detail.detail_number}"
        self.graph.add_node(
            node_id,
            label="Detail",
            detail_number=detail.detail_number,
            sheet_number=detail.sheet_number,
            title=detail.title,
        )
        sheet_node = f"sheet:{detail.sheet_number}"
        if self.graph.has_node(sheet_node):
            self.graph.add_edge(sheet_node, node_id, relationship="CONTAINS_DETAIL")

    def add_callout(self, callout: Callout) -> None:
        self.callouts.append(callout)
        callout_idx = len(self.callouts)
        node_id = f"callout:{callout.source_sheet}:{callout_idx}"
        self.graph.add_node(
            node_id,
            label="Callout",
            raw_text=callout.raw_text,
            source_sheet=callout.source_sheet,
            target_detail=callout.target_detail,
            target_sheet=callout.target_sheet,
            page_index=callout.page_index,
            bbox=callout.bbox.model_dump() if callout.bbox else None,
        )
        sheet_node = f"sheet:{callout.source_sheet}"
        if self.graph.has_node(sheet_node):
            self.graph.add_edge(sheet_node, node_id, relationship="HAS_CALLOUT")

    def add_door_tag(self, door_tag: DoorTag) -> None:
        self.door_tags.append(door_tag)
        tag_idx = len(self.door_tags)
        node_id = f"doortag:{door_tag.sheet_number}:{door_tag.tag_id}:{tag_idx}"
        self.graph.add_node(
            node_id,
            label="DoorTag",
            tag_id=door_tag.tag_id,
            sheet_number=door_tag.sheet_number,
            page_index=door_tag.page_index,
            bbox=door_tag.bbox.model_dump() if door_tag.bbox else None,
        )
        sheet_node = f"sheet:{door_tag.sheet_number}"
        if self.graph.has_node(sheet_node):
            self.graph.add_edge(sheet_node, node_id, relationship="HAS_DOOR_TAG")

    def add_door_schedule_item(self, item: DoorScheduleItem) -> None:
        self.door_schedule[item.door_number] = item
        node_id = f"doorschedule:{item.door_number}"
        self.graph.add_node(
            node_id,
            label="DoorScheduleItem",
            door_number=item.door_number,
            sheet_number=item.sheet_number,
            width=item.width,
            height=item.height,
            door_type=item.door_type,
            fire_rating=item.fire_rating,
        )

    def add_keynote(self, keynote: Keynote) -> None:
        self.keynotes.append(keynote)
        k_idx = len(self.keynotes)
        node_id = f"keynote:{keynote.sheet_number}:{keynote.code}:{k_idx}"
        self.graph.add_node(
            node_id,
            label="Keynote",
            code=keynote.code,
            sheet_number=keynote.sheet_number,
            page_index=keynote.page_index,
            bbox=keynote.bbox.model_dump() if keynote.bbox else None,
        )
        sheet_node = f"sheet:{keynote.sheet_number}"
        if self.graph.has_node(sheet_node):
            self.graph.add_edge(sheet_node, node_id, relationship="USES_KEYNOTE")

    def add_legend_item(self, legend_item: LegendItem) -> None:
        key = (legend_item.sheet_number, legend_item.code)
        self.legend_items[key] = legend_item
        node_id = f"legend:{legend_item.sheet_number}:{legend_item.code}"
        self.graph.add_node(
            node_id,
            label="LegendItem",
            code=legend_item.code,
            sheet_number=legend_item.sheet_number,
            description=legend_item.description,
        )
        sheet_node = f"sheet:{legend_item.sheet_number}"
        if self.graph.has_node(sheet_node):
            self.graph.add_edge(sheet_node, node_id, relationship="DEFINES_LEGEND_ITEM")

    def add_sheet_index_item(self, index_item: SheetIndexItem) -> None:
        self.sheet_index[index_item.sheet_number] = index_item
        node_id = f"sheetindex:{index_item.sheet_number}"
        self.graph.add_node(
            node_id,
            label="SheetIndexItem",
            sheet_number=index_item.sheet_number,
            title=index_item.title,
            revision=index_item.revision,
        )

    def link_entities(self) -> None:
        """Resolve and connect relationships across drawing nodes."""
        # 1. Connect Callouts to Details
        for idx, callout in enumerate(self.callouts, start=1):
            callout_node = f"callout:{callout.source_sheet}:{idx}"
            target_key = (callout.target_sheet, callout.target_detail)
            if target_key in self.details:
                detail_node = f"detail:{callout.target_sheet}:{callout.target_detail}"
                self.graph.add_edge(callout_node, detail_node, relationship="REFERENCES")

        # 2. Connect DoorTags to DoorSchedule
        for idx, tag in enumerate(self.door_tags, start=1):
            tag_node = f"doortag:{tag.sheet_number}:{tag.tag_id}:{idx}"
            if tag.tag_id in self.door_schedule:
                schedule_node = f"doorschedule:{tag.tag_id}"
                self.graph.add_edge(tag_node, schedule_node, relationship="RECONCILED_WITH")

        # 3. Connect Keynotes to LegendItems
        for idx, kn in enumerate(self.keynotes, start=1):
            kn_node = f"keynote:{kn.sheet_number}:{kn.code}:{idx}"
            # Check sheet-specific legend first, then global
            legend_key = (kn.sheet_number, kn.code)
            if legend_key in self.legend_items:
                legend_node = f"legend:{kn.sheet_number}:{kn.code}"
                self.graph.add_edge(kn_node, legend_node, relationship="DEFINED_IN")

    def find_dead_end_callouts(self) -> List[Dict[str, Any]]:
        """Identify callouts referencing nonexistent sheets or details."""
        discrepancies = []
        for callout in self.callouts:
            target_sheet_exists = callout.target_sheet in self.sheets
            detail_key = (callout.target_sheet, callout.target_detail) if callout.target_detail else None
            target_detail_exists = detail_key in self.details if detail_key else True
            target_sheet_has_details = any(s == callout.target_sheet for s, _ in self.details)

            if not target_sheet_exists:
                discrepancies.append({
                    "type": "MISSING_TARGET_SHEET",
                    "callout": callout,
                    "message": f"Callout '{callout.raw_text}' references Sheet '{callout.target_sheet}' which is not in the drawing set.",
                    "details": {
                        "source_sheet": callout.source_sheet,
                        "target_sheet": callout.target_sheet,
                        "target_detail": callout.target_detail,
                    }
                })
            elif callout.target_detail and target_sheet_has_details and not target_detail_exists:
                discrepancies.append({
                    "type": "MISSING_TARGET_DETAIL",
                    "callout": callout,
                    "message": f"Callout '{callout.raw_text}' references Detail '{callout.target_detail}' on Sheet '{callout.target_sheet}', but Detail '{callout.target_detail}' does not exist on that sheet.",
                    "details": {
                        "source_sheet": callout.source_sheet,
                        "target_sheet": callout.target_sheet,
                        "target_detail": callout.target_detail,
                    }
                })
        return discrepancies

    def find_sheet_index_mismatches(self) -> List[Dict[str, Any]]:
        """Identify missing, unindexed sheets or revision mismatches."""
        discrepancies = []
        # Check actual sheets against index
        for sheet_num, sheet in self.sheets.items():
            if self.sheet_index and sheet_num not in self.sheet_index:
                discrepancies.append({
                    "type": "UNINDEXED_SHEET",
                    "sheet": sheet,
                    "message": f"Sheet '{sheet_num}' ({sheet.title}) exists in drawings but is omitted from the Sheet Index.",
                    "details": {"sheet_number": sheet_num, "revision": sheet.revision}
                })
            elif sheet_num in self.sheet_index:
                indexed_rev = self.sheet_index[sheet_num].revision
                if sheet.revision and indexed_rev and sheet.revision != indexed_rev:
                    discrepancies.append({
                        "type": "REVISION_MISMATCH",
                        "sheet": sheet,
                        "message": f"Sheet '{sheet_num}' revision mismatch: Drawing is Rev {sheet.revision}, but Sheet Index lists Rev {indexed_rev}.",
                        "details": {"sheet_number": sheet_num, "sheet_rev": sheet.revision, "index_rev": indexed_rev}
                    })

        # Check index items that have no corresponding sheet
        for index_num, index_item in self.sheet_index.items():
            if index_num not in self.sheets:
                discrepancies.append({
                    "type": "MISSING_SHEET_IN_SET",
                    "index_item": index_item,
                    "message": f"Sheet Index lists '{index_num}' ({index_item.title}), but this sheet is missing from the drawing set.",
                    "details": {"sheet_number": index_num}
                })
        return discrepancies

    def find_door_schedule_discrepancies(self) -> List[Dict[str, Any]]:
        """Identify door tags missing from schedule or schedule doors unplaced on plans."""
        discrepancies = []
        tagged_door_ids = set()

        for tag in self.door_tags:
            tagged_door_ids.add(tag.tag_id)
            if self.door_schedule and tag.tag_id not in self.door_schedule:
                discrepancies.append({
                    "type": "UNSCHEDULED_DOOR_TAG",
                    "door_tag": tag,
                    "message": f"Door '{tag.tag_id}' is tagged on Sheet '{tag.sheet_number}' but is missing from the Door Schedule.",
                    "details": {"door_number": tag.tag_id, "sheet_number": tag.sheet_number}
                })

        # Check doors in schedule that were never tagged on plan sheets
        for door_num, schedule_item in self.door_schedule.items():
            if self.door_tags and door_num not in tagged_door_ids:
                discrepancies.append({
                    "type": "UNPLACED_SCHEDULE_DOOR",
                    "schedule_item": schedule_item,
                    "message": f"Door '{door_num}' is defined in Door Schedule ({schedule_item.width}x{schedule_item.height}) but is never tagged on any floor plan.",
                    "details": {"door_number": door_num, "sheet_number": schedule_item.sheet_number}
                })
        return discrepancies

    def find_verified_callouts(self) -> List[Callout]:
        """Identify callouts that successfully resolve to an existing sheet and detail."""
        verified = []
        for callout in self.callouts:
            if callout.target_sheet in self.sheets:
                target_sheet = self.sheets[callout.target_sheet]
                detail_key = (callout.target_sheet, callout.target_detail) if callout.target_detail else None
                if detail_key and detail_key in self.details:
                    target_detail = self.details[detail_key]
                    callout.is_verified = True
                    callout.target_page_index = target_sheet.page_index
                    callout.target_detail_bbox = target_detail.bbox
                    if callout.raw_text not in target_detail.referencing_callouts:
                        target_detail.referencing_callouts.append(callout.raw_text)
                    verified.append(callout)
                else:
                    # Target sheet exists in drawing set
                    target_sheet_has_details = any(s == callout.target_sheet for s, _ in self.details)
                    if callout.target_detail and target_sheet_has_details and detail_key not in self.details:
                        # Target sheet explicitly defines details, but this detail does not exist
                        continue
                    callout.is_verified = True
                    callout.target_page_index = target_sheet.page_index
                    verified.append(callout)
        return verified

    def find_keynote_reconciliation(self) -> Dict[str, Any]:
        """
        Reconcile plan keynotes against sheet legends.
        Returns:
          - valid_keynotes: keynotes on plans matching legend
          - orphaned_keynotes: keynotes on plans missing from legend
          - used_legend_items: legend items used on plans with usage counts
          - unused_legend_items: legend items defined but never placed
        """
        # Count usage per (sheet_number, code) and per code
        usage_by_sheet: Dict[Tuple[str, str], int] = {}
        for kn in self.keynotes:
            key = (kn.sheet_number, kn.code)
            usage_by_sheet[key] = usage_by_sheet.get(key, 0) + 1

        valid_keynotes: List[Keynote] = []
        orphaned_keynotes: List[Keynote] = []

        for kn in self.keynotes:
            key = (kn.sheet_number, kn.code)
            has_def = key in self.legend_items or any(item.code == kn.code for item in self.legend_items.values())
            if has_def:
                kn.is_valid = True
                valid_keynotes.append(kn)
            else:
                orphaned_keynotes.append(kn)

        used_legend_items: List[LegendItem] = []
        unused_legend_items: List[LegendItem] = []

        for (sh_num, code), item in self.legend_items.items():
            count = usage_by_sheet.get((sh_num, code), 0)
            item.usage_count = count
            if count > 0:
                used_legend_items.append(item)
            else:
                unused_legend_items.append(item)

        return {
            "valid_keynotes": valid_keynotes,
            "orphaned_keynotes": orphaned_keynotes,
            "used_legend_items": used_legend_items,
            "unused_legend_items": unused_legend_items,
        }

    def get_sheet_page_index(self, sheet_number: str) -> Optional[int]:
        """Lookup 0-based page index for a given sheet number."""
        if sheet_number in self.sheets:
            return self.sheets[sheet_number].page_index
        return None

    def get_detail(self, sheet_number: str, detail_number: str) -> Optional[Detail]:
        """Lookup detail object for a given sheet and detail number."""
        return self.details.get((sheet_number, detail_number))

    def find_orphaned_keynotes(self) -> List[Dict[str, Any]]:
        """Identify keynote tags on sheets without matching legend definitions."""
        discrepancies = []
        for kn in self.keynotes:
            # Check sheet-specific legend
            has_definition = (kn.sheet_number, kn.code) in self.legend_items
            # Fallback: check if defined on any sheet
            if not has_definition:
                has_definition = any(item.code == kn.code for item in self.legend_items.values())

            if not has_definition:
                discrepancies.append({
                    "type": "ORPHANED_KEYNOTE",
                    "keynote": kn,
                    "message": f"Keynote '{kn.code}' on Sheet '{kn.sheet_number}' has no definition in the Keynotes Legend.",
                    "details": {"code": kn.code, "sheet_number": kn.sheet_number}
                })
        return discrepancies

    def get_summary(self) -> Dict[str, Any]:
        return {
            "total_nodes": self.graph.number_of_nodes(),
            "total_edges": self.graph.number_of_edges(),
            "sheets_count": len(self.sheets),
            "details_count": len(self.details),
            "callouts_count": len(self.callouts),
            "door_tags_count": len(self.door_tags),
            "door_schedule_count": len(self.door_schedule),
            "keynotes_count": len(self.keynotes),
            "legend_items_count": len(self.legend_items),
        }

    def export_graph_data(self) -> Dict[str, Any]:
        """Format nodes and edges for PyVis / frontend rendering."""
        nodes = []
        edges = []

        type_colors = {
            "Sheet": "#2563EB",            # Blue
            "Detail": "#059669",           # Emerald
            "Callout": "#D97706",          # Amber
            "DoorTag": "#7C3AED",          # Purple
            "DoorScheduleItem": "#4F46E5", # Indigo
            "Keynote": "#DB2777",          # Pink
            "LegendItem": "#0D9488",       # Teal
            "SheetIndexItem": "#64748B",   # Slate
        }

        for node_id, attrs in self.graph.nodes(data=True):
            label_type = attrs.get("label", "Entity")
            nodes.append({
                "id": node_id,
                "label": attrs.get("sheet_number") or attrs.get("raw_text") or attrs.get("tag_id") or attrs.get("code") or node_id,
                "title": f"<b>{label_type}</b><br>{attrs.get('title', '')}",
                "group": label_type,
                "color": type_colors.get(label_type, "#64748B"),
            })

        for u, v, data in self.graph.edges(data=True):
            edges.append({
                "from": u,
                "to": v,
                "label": data.get("relationship", ""),
                "arrows": "to",
            })

        return {"nodes": nodes, "edges": edges}
