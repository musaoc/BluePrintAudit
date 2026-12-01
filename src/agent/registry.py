"""
Runtime Context Registry for non-serializable objects (Graph Stores, Pydantic objects)
across LangGraph node invocations and checkpoint transitions.
"""

from typing import Dict, Optional
from src.graph.base import BaseGraphStore
from src.models import AuditReport

_GRAPH_REGISTRY: Dict[str, BaseGraphStore] = {}
_REPORT_REGISTRY: Dict[str, AuditReport] = {}


def register_graph_store(store: BaseGraphStore, store_id: Optional[str] = None) -> str:
    """Store graph backend in memory and return reference ID."""
    sid = store_id or f"graph_store_{id(store)}"
    _GRAPH_REGISTRY[sid] = store
    return sid


def get_stored_graph(store_id: Optional[str]) -> Optional[BaseGraphStore]:
    """Retrieve graph backend from memory by reference ID."""
    if not store_id:
        return None
    return _GRAPH_REGISTRY.get(store_id)


def register_audit_report(report: AuditReport, report_id: Optional[str] = None) -> str:
    """Store AuditReport in memory and return reference ID."""
    rid = report_id or f"report_{id(report)}"
    _REPORT_REGISTRY[rid] = report
    return rid


def get_stored_report(report_id: Optional[str]) -> Optional[AuditReport]:
    """Retrieve AuditReport from memory by reference ID."""
    if not report_id:
        return None
    return _REPORT_REGISTRY.get(report_id)
