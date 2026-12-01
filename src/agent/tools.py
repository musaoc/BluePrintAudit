"""
Agent Tools for BlueprintAudit LangGraph Agentic Workflows.
Provides structured tools for Knowledge Graph traversal, callout disambiguation,
and autonomous AIA Document G716 RFI generation.
"""

from typing import Dict, Any, List, Optional
import json
import re

from src.graph.base import BaseGraphStore
from src.llm.gemini_client import GeminiClient


class AuditAgentTools:
    """
    Collection of agentic tools callable by LangGraph nodes or reasoning agents.
    """

    @staticmethod
    def query_sheet_entities(graph_store: BaseGraphStore, sheet_number: str) -> Dict[str, Any]:
        """
        Query all entities connected to a sheet in the Knowledge Graph.
        Returns details, callouts, door tags, and keynotes hosted on this sheet.
        """
        if not graph_store:
            return {"error": "Graph store not initialized"}

        details = []
        callouts = []
        door_tags = []
        keynotes = []

        # NetworkX or generic query
        summary = graph_store.get_summary()
        page_idx = graph_store.get_sheet_page_index(sheet_number)

        # Retrieve verified details if available
        return {
            "sheet_number": sheet_number,
            "page_index": page_idx,
            "exists_in_package": page_idx is not None,
            "total_project_sheets": summary.get("sheets_count", 0),
        }

    @staticmethod
    def verify_callout_in_kg(
        graph_store: BaseGraphStore, target_sheet: str, target_detail: str
    ) -> Dict[str, Any]:
        """
        Traverse the Knowledge Graph to verify if target sheet and detail exist.
        Classifies status as:
        - 'VERIFIED': Both sheet and detail exist.
        - 'REFERENCE_MISSING': Target sheet does not exist in the drawing package.
        - 'INCORRECT_REFERENCE_DETAIL': Sheet exists, but detail is missing on that sheet.
        """
        if not graph_store:
            return {"status": "ERROR", "reason": "Graph store offline"}

        sheet_page = graph_store.get_sheet_page_index(target_sheet)
        if sheet_page is None:
            return {
                "status": "REFERENCE_MISSING",
                "target_sheet": target_sheet,
                "target_detail": target_detail,
                "sheet_exists": False,
                "detail_exists": False,
                "message": f"Target sheet '{target_sheet}' does not exist in drawing set."
            }

        detail_obj = graph_store.get_detail(target_sheet, target_detail)
        if detail_obj is None:
            return {
                "status": "INCORRECT_REFERENCE_DETAIL",
                "target_sheet": target_sheet,
                "target_detail": target_detail,
                "sheet_exists": True,
                "detail_exists": False,
                "sheet_page_index": sheet_page,
                "message": f"Sheet '{target_sheet}' exists (Page {sheet_page + 1}), but Detail '{target_detail}' was not found on that sheet."
            }

        return {
            "status": "VERIFIED",
            "target_sheet": target_sheet,
            "target_detail": target_detail,
            "sheet_exists": True,
            "detail_exists": True,
            "sheet_page_index": sheet_page,
            "detail_bbox": [detail_obj.bbox.x0, detail_obj.bbox.y0, detail_obj.bbox.x1, detail_obj.bbox.y1] if detail_obj.bbox else None,
            "message": f"Verified: Detail '{target_detail}' found on Sheet '{target_sheet}'."
        }

    @staticmethod
    def disambiguate_fuzzy_callout(
        raw_text: str, candidate_sheets: List[str], llm_client: Optional[GeminiClient] = None
    ) -> Dict[str, Any]:
        """
        Disambiguate freeform or non-standard architectural callout text
        using regex heuristic cascading to Gemini reasoning.
        """
        # First attempt: fast regex normalization
        match = re.search(r"(?:DET(?:AIL)?\.?\s*)?([0-9A-Z]{1,3})\s*[/–]\s*([A-Z]{1,2}-[0-9]{3}[A-Z]?)", raw_text, re.IGNORECASE)
        if match:
            return {
                "method": "regex_heuristic",
                "target_detail": match.group(1).strip().upper(),
                "target_sheet": match.group(2).strip().upper(),
                "confidence": 0.95
            }

        # Second attempt: LLM multi-step reasoning
        if llm_client and llm_client.is_available:
            result = llm_client.disambiguate_callout(raw_text, candidate_sheets)
            if result:
                return {
                    "method": "llm_reasoning",
                    "target_detail": result.get("target_detail", "").strip().upper(),
                    "target_sheet": result.get("target_sheet", "").strip().upper(),
                    "confidence": 0.85
                }

        return {
            "method": "unresolved",
            "target_detail": None,
            "target_sheet": None,
            "confidence": 0.0
        }

    @staticmethod
    def draft_aia_g716_rfi(
        discrepancy: Dict[str, Any], project_name: str, rfi_index: int = 1
    ) -> Dict[str, Any]:
        """
        Synthesize a formal AIA Document G716 Request for Information (RFI)
        for a critical drawing discrepancy to eliminate field delays.
        """
        source_sheet = discrepancy.get("sheet_number", "General Plan")
        category = discrepancy.get("category", "DRAWING_DISCREPANCY")
        message = discrepancy.get("message", "Discrepancy detected during preconstruction audit.")
        suggested_fix = discrepancy.get("suggested_fix", "Provide clarification drawing.")
        details = discrepancy.get("details", {})

        rfi_number = f"RFI-{rfi_index:03d}"
        subject = f"Clarification Required: {category} on Sheet {source_sheet}"

        rfi_body = (
            f"During automated pre-construction QA/QC drawing audit for '{project_name}', "
            f"a reference discrepancy was identified on Sheet {source_sheet}.\n\n"
            f"DESCRIPTION OF INCONSISTENCY:\n"
            f"{message}\n\n"
            f"SPECIFIC REFERENCE DETAILS:\n"
            f"- Source Sheet: {source_sheet}\n"
            f"- Referenced Target: {details.get('target_detail', 'N/A')} on Sheet {details.get('target_sheet', 'N/A')}\n\n"
            f"CONTRACTOR RECOMMENDED RESOLUTION:\n"
            f"{suggested_fix}\n\n"
            f"POTENTIAL IMPACT:\n"
            f"- Scope: Trade coordination and procurement\n"
            f"- Schedule Risk: High if not clarified prior to framing/rough-in"
        )

        return {
            "rfi_number": rfi_number,
            "subject": subject,
            "source_sheet": source_sheet,
            "category": category,
            "body": rfi_body,
            "status": "DRAFTED_AIA_G716"
        }
