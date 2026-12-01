"""
LangGraph StateGraph Builder & Orchestrator for BlueprintAudit AI.
Compiles a directed cyclic state machine connecting Document AI,
Property Knowledge Graph hydration, deterministic audit rules,
agentic RFI synthesis, and Bluebeam PDF markup generation.
"""

from typing import Optional, Dict, Any, Tuple, Generator
from pathlib import Path
import logging

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from src.agent.state import AuditGraphState
from src.agent.nodes import (
    parse_documents_node,
    hydrate_knowledge_graph_node,
    deterministic_rules_node,
    evaluate_ambiguity_node,
    agentic_reasoning_node,
    markup_generation_node,
    executive_brief_node,
)
from src.agent.registry import get_stored_graph, get_stored_report
from src.models import AuditReport
from src.graph.base import BaseGraphStore

logger = logging.getLogger(__name__)


def should_run_agentic_reasoning(state: AuditGraphState) -> str:
    """
    Conditional routing edge function:
    Routes to 'agentic_reasoning' if critical discrepancies or ambiguous callouts exist.
    Otherwise jumps directly to 'markup_generation'.
    """
    ambiguous = state.get("ambiguous_callouts", [])
    if len(ambiguous) > 0:
        return "agentic_reasoning"
    return "markup_generation"


def build_audit_graph(checkpointer: Optional[Any] = None) -> Any:
    """
    Construct and compile the BlueprintAudit LangGraph StateGraph.
    """
    workflow = StateGraph(AuditGraphState)

    # Register Nodes
    workflow.add_node("parse_documents", parse_documents_node)
    workflow.add_node("hydrate_knowledge_graph", hydrate_knowledge_graph_node)
    workflow.add_node("deterministic_rules", deterministic_rules_node)
    workflow.add_node("evaluate_ambiguity", evaluate_ambiguity_node)
    workflow.add_node("agentic_reasoning", agentic_reasoning_node)
    workflow.add_node("markup_generation", markup_generation_node)
    workflow.add_node("executive_brief", executive_brief_node)

    # Register Edges
    workflow.add_edge(START, "parse_documents")
    workflow.add_edge("parse_documents", "hydrate_knowledge_graph")
    workflow.add_edge("hydrate_knowledge_graph", "deterministic_rules")
    workflow.add_edge("deterministic_rules", "evaluate_ambiguity")

    # Conditional Branching
    workflow.add_conditional_edges(
        "evaluate_ambiguity",
        should_run_agentic_reasoning,
        {
            "agentic_reasoning": "agentic_reasoning",
            "markup_generation": "markup_generation",
        }
    )

    workflow.add_edge("agentic_reasoning", "markup_generation")
    workflow.add_edge("markup_generation", "executive_brief")
    workflow.add_edge("executive_brief", END)

    if checkpointer is None:
        checkpointer = MemorySaver()

    return workflow.compile(checkpointer=checkpointer)


class LangGraphAuditPipeline:
    """
    Orchestration wrapper providing clean API for executing the LangGraph StateGraph.
    Drop-in compatibility with BlueprintAuditPipeline output signature.
    """

    def __init__(self, graph_backend: str = "networkx"):
        self.graph_backend = graph_backend
        self.checkpointer = MemorySaver()
        self.app = build_audit_graph(checkpointer=self.checkpointer)

    def process(
        self,
        pdf_path: str,
        output_pdf_name: str = "markedup_audit_findings.pdf",
        thread_id: str = "audit_thread_01"
    ) -> Tuple[AuditReport, BaseGraphStore, str]:
        """
        Execute full LangGraph state machine synchronously.
        Returns (AuditReport, BaseGraphStore, markedup_pdf_path).
        """
        initial_state: AuditGraphState = {
            "pdf_path": str(pdf_path),
            "project_name": Path(pdf_path).stem,
            "output_pdf_name": output_pdf_name,
            "graph_backend": self.graph_backend,
            "logs": [],
            "errors": [],
            "rfi_drafts": [],
        }

        config = {"configurable": {"thread_id": thread_id}}
        final_state = self.app.invoke(initial_state, config=config)

        report = get_stored_report(final_state.get("audit_report_id"))
        graph_store = get_stored_graph(final_state.get("graph_store_id"))
        output_pdf_path = final_state.get("output_pdf_path", "")

        return report, graph_store, output_pdf_path

    def stream_steps(
        self,
        pdf_path: str,
        output_pdf_name: str = "markedup_audit_findings.pdf",
        thread_id: str = "stream_thread_01"
    ) -> Generator[Dict[str, Any], None, None]:
        """
        Stream state updates node-by-node for real-time observability.
        """
        initial_state: AuditGraphState = {
            "pdf_path": str(pdf_path),
            "project_name": Path(pdf_path).stem,
            "output_pdf_name": output_pdf_name,
            "graph_backend": self.graph_backend,
            "logs": [],
            "errors": [],
            "rfi_drafts": [],
        }

        config = {"configurable": {"thread_id": thread_id}}
        for event in self.app.stream(initial_state, config=config):
            yield event
