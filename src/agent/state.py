"""
State definition for BlueprintAudit LangGraph Agentic Workflow.
Defines schema-enforced TypedDict for state transitions across graph nodes.
Uses serializable primitives and registry IDs to support LangGraph checkpointing.
"""

from typing import TypedDict, List, Dict, Any, Optional


class AuditGraphState(TypedDict, total=False):
    """
    State container passed through the LangGraph StateGraph.
    Tracks document ingestion, graph hydration, deterministic findings,
    agentic tool invocations, RFI synthesis, and markup generation.
    All fields are JSON/Msgpack serializable for checkpointer persistence.
    """
    pdf_path: str
    project_name: str
    output_pdf_name: str
    output_pdf_path: Optional[str]
    graph_backend: str
    graph_store_id: Optional[str]
    audit_report_id: Optional[str]

    # Extracted CAD & Schedule entities (serializable dicts)
    spatial_data: Dict[str, Any]
    table_data: Dict[str, Any]

    # Property Knowledge Graph summary
    graph_summary: Dict[str, Any]

    # Audit findings & verified links (serializable dicts)
    findings_count: int
    findings_summary: Dict[str, Any]
    verified_callouts_count: int

    # Agentic reasoning, reflection & RFI drafts
    ambiguous_callouts: List[Dict[str, Any]]
    resolved_callouts: List[Dict[str, Any]]
    rfi_drafts: List[Dict[str, Any]]

    # Final summary & synthesis
    executive_summary: Optional[str]

    # Tracing & status
    current_node: str
    status: str
    logs: List[str]
    errors: List[str]
