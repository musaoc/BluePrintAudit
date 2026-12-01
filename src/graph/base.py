"""
Abstract Base Knowledge Graph interface for construction drawing entities and relationships.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from src.models import (
    Sheet, Detail, Callout, Keynote, LegendItem, SheetIndexItem,
    DoorTag, DoorScheduleItem
)


class BaseGraphStore(ABC):
    """
    Abstract interface for managing drawing entities and querying cross-references.
    Subclasses provide in-memory (NetworkX) or persistent (Neo4j) graph backends.
    """

    @abstractmethod
    def add_sheet(self, sheet: Sheet) -> None:
        pass

    @abstractmethod
    def add_detail(self, detail: Detail) -> None:
        pass

    @abstractmethod
    def add_callout(self, callout: Callout) -> None:
        pass

    @abstractmethod
    def add_door_tag(self, door_tag: DoorTag) -> None:
        pass

    @abstractmethod
    def add_door_schedule_item(self, item: DoorScheduleItem) -> None:
        pass

    @abstractmethod
    def add_keynote(self, keynote: Keynote) -> None:
        pass

    @abstractmethod
    def add_legend_item(self, legend_item: LegendItem) -> None:
        pass

    @abstractmethod
    def add_sheet_index_item(self, index_item: SheetIndexItem) -> None:
        pass

    @abstractmethod
    def link_entities(self) -> None:
        """Resolve and connect relationships (e.g. Callout -> Detail, DoorTag -> Schedule)."""
        pass

    @abstractmethod
    def find_dead_end_callouts(self) -> List[Dict[str, Any]]:
        """Identify callouts pointing to sheets or details that do not exist."""
        pass

    @abstractmethod
    def find_sheet_index_mismatches(self) -> List[Dict[str, Any]]:
        """Identify sheets not in sheet index, or index entries without actual sheets."""
        pass

    @abstractmethod
    def find_door_schedule_discrepancies(self) -> List[Dict[str, Any]]:
        """Identify door tags missing from schedule or schedule doors unplaced on plans."""
        pass

    @abstractmethod
    def find_orphaned_keynotes(self) -> List[Dict[str, Any]]:
        """Identify keynote tags on sheets not defined in sheet keynotes legend."""
        pass

    @abstractmethod
    def find_verified_callouts(self) -> List[Callout]:
        """Identify callouts that successfully resolve to an existing sheet and detail."""
        pass

    @abstractmethod
    def find_keynote_reconciliation(self) -> Dict[str, Any]:
        """Reconcile plan keynotes against sheet legends, tracking used and unused notes."""
        pass

    @abstractmethod
    def get_sheet_page_index(self, sheet_number: str) -> Optional[int]:
        """Lookup 0-based page index for a given sheet number."""
        pass

    @abstractmethod
    def get_detail(self, sheet_number: str, detail_number: str) -> Optional[Detail]:
        """Lookup detail object for a given sheet and detail number."""
        pass

    @abstractmethod
    def get_summary(self) -> Dict[str, Any]:
        """Return counts of nodes, edges, and entity types."""
        pass

    @abstractmethod
    def export_graph_data(self) -> Dict[str, Any]:
        """Export nodes and links format for UI visualization (e.g. PyVis / Streamlit)."""
        pass
