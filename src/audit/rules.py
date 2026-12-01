"""
Deterministic ConTech QA/QC audit rules for construction drawings.
Checks cross-references, schedules, sheet indices, and keynotes.
Provides granular discrepancy categories and AI RFI synthesis.
"""

from typing import List, Optional
from src.models import (
    AuditFinding, AuditSeverity, AuditCategory, BoundingBox
)
from src.graph.base import BaseGraphStore
from src.llm import GeminiClient


class AuditRules:
    """
    Executes precision rule checks against the hydrated Knowledge Graph.
    """

    @staticmethod
    def audit_dead_end_callouts(
        graph_store: BaseGraphStore,
        llm_client: Optional[GeminiClient] = None,
        generate_rfi: bool = False
    ) -> List[AuditFinding]:
        """
        Detect callouts pointing to sheets or details that do not exist.
        Differentiates between REFERENCE_MISSING and INCORRECT_REFERENCE_DETAIL.
        """
        findings: List[AuditFinding] = []
        raw_issues = graph_store.find_dead_end_callouts()

        for idx, issue in enumerate(raw_issues, start=1):
            callout = issue.get("callout")
            issue_type = issue.get("type")
            bbox = callout.bbox if callout else None
            page_idx = callout.page_index if callout else 0
            source_sheet = callout.source_sheet if callout else "UNKNOWN"

            if issue_type == "MISSING_TARGET_SHEET":
                category = AuditCategory.REFERENCE_MISSING
                suggested = (
                    f"Ensure sheet '{callout.target_sheet}' is included in the drawing set, "
                    f"or update callout '{callout.raw_text}' on sheet {source_sheet} to reference the correct sheet."
                )
            else:
                category = AuditCategory.INCORRECT_REFERENCE_DETAIL
                suggested = (
                    f"Draw Detail '{callout.target_detail}' on sheet '{callout.target_sheet}', "
                    f"or correct callout '{callout.raw_text}' on sheet {source_sheet}."
                )

            finding = AuditFinding(
                id=f"ERR-CALLOUT-{idx:03d}",
                category=category,
                severity=AuditSeverity.ERROR,
                sheet_number=source_sheet,
                page_index=page_idx,
                bbox=bbox,
                message=issue["message"],
                details=issue.get("details", {}),
                suggested_fix=suggested,
            )

            # Optional AI RFI draft generation via Gemini
            if generate_rfi and llm_client and llm_client.is_available:
                rfi_prompt = (
                    f"Draft a concise 2-sentence formal contractor Request For Information (RFI) for this blueprint issue:\n"
                    f"Issue: {finding.message}\nSheet: {source_sheet}\nRecommendation: {suggested}"
                )
                try:
                    rfi_resp = llm_client.generate(rfi_prompt)
                    if rfi_resp:
                        finding.rfi_draft = rfi_resp.strip()
                except Exception:
                    pass

            findings.append(finding)
        return findings

    @staticmethod
    def audit_sheet_index(graph_store: BaseGraphStore) -> List[AuditFinding]:
        """
        Verify compliance between drawings in the set and the master Sheet Index.
        """
        findings: List[AuditFinding] = []
        raw_issues = graph_store.find_sheet_index_mismatches()

        for idx, issue in enumerate(raw_issues, start=1):
            issue_type = issue.get("type")
            sheet = issue.get("sheet")
            index_item = issue.get("index_item")

            if issue_type == "UNINDEXED_SHEET":
                findings.append(AuditFinding(
                    id=f"WARN-INDEX-{idx:03d}",
                    category=AuditCategory.SHEET_INDEX_MISMATCH,
                    severity=AuditSeverity.WARNING,
                    sheet_number=sheet.sheet_number,
                    page_index=sheet.page_index,
                    bbox=sheet.bbox,
                    message=issue["message"],
                    details=issue.get("details", {}),
                    suggested_fix=f"Add sheet '{sheet.sheet_number}' ({sheet.title}) to the Sheet Index table on the Cover sheet.",
                ))
            elif issue_type == "MISSING_SHEET_IN_SET":
                findings.append(AuditFinding(
                    id=f"ERR-INDEX-{idx:03d}",
                    category=AuditCategory.SHEET_INDEX_MISMATCH,
                    severity=AuditSeverity.ERROR,
                    sheet_number="G-001",
                    page_index=0,
                    bbox=None,
                    message=issue["message"],
                    details=issue.get("details", {}),
                    suggested_fix=f"Add the missing sheet '{index_item.sheet_number}' to the drawing package or remove it from the Sheet Index.",
                ))
            elif issue_type == "REVISION_MISMATCH":
                findings.append(AuditFinding(
                    id=f"WARN-REV-{idx:03d}",
                    category=AuditCategory.SHEET_INDEX_MISMATCH,
                    severity=AuditSeverity.WARNING,
                    sheet_number=sheet.sheet_number,
                    page_index=sheet.page_index,
                    bbox=sheet.bbox,
                    message=issue["message"],
                    details=issue.get("details", {}),
                    suggested_fix=f"Sync revision number between sheet '{sheet.sheet_number}' and the Sheet Index.",
                ))
        return findings

    @staticmethod
    def audit_door_schedules(graph_store: BaseGraphStore) -> List[AuditFinding]:
        """
        Reconcile door tags on floor plans with the master Door Schedule.
        """
        findings: List[AuditFinding] = []
        raw_issues = graph_store.find_door_schedule_discrepancies()

        for idx, issue in enumerate(raw_issues, start=1):
            issue_type = issue.get("type")
            door_tag = issue.get("door_tag")
            schedule_item = issue.get("schedule_item")

            if issue_type == "UNSCHEDULED_DOOR_TAG":
                findings.append(AuditFinding(
                    id=f"ERR-DOOR-{idx:03d}",
                    category=AuditCategory.DOOR_SCHEDULE_SYNC,
                    severity=AuditSeverity.ERROR,
                    sheet_number=door_tag.sheet_number,
                    page_index=door_tag.page_index,
                    bbox=door_tag.bbox,
                    message=issue["message"],
                    details=issue.get("details", {}),
                    suggested_fix=f"Add an entry for Door '{door_tag.tag_id}' in the Door Schedule table with dimensions and hardware specifications.",
                ))
            elif issue_type == "UNPLACED_SCHEDULE_DOOR":
                findings.append(AuditFinding(
                    id=f"WARN-DOOR-{idx:03d}",
                    category=AuditCategory.DOOR_SCHEDULE_SYNC,
                    severity=AuditSeverity.WARNING,
                    sheet_number=schedule_item.sheet_number,
                    page_index=0,
                    bbox=None,
                    message=issue["message"],
                    details=issue.get("details", {}),
                    suggested_fix=f"Verify if Door '{schedule_item.door_number}' is required. Place door tag on the corresponding floor plan or remove row from Door Schedule.",
                ))
        return findings

    @staticmethod
    def audit_orphaned_keynotes(graph_store: BaseGraphStore) -> List[AuditFinding]:
        """
        Verify keynote tags on drawings against sheet legends (backward compatible).
        """
        findings: List[AuditFinding] = []
        raw_issues = graph_store.find_orphaned_keynotes()

        for idx, issue in enumerate(raw_issues, start=1):
            kn = issue.get("keynote")
            findings.append(AuditFinding(
                id=f"ERR-KEYNOTE-{idx:03d}",
                category=AuditCategory.KEYNOTE_ORPHAN,
                severity=AuditSeverity.ERROR,
                sheet_number=kn.sheet_number,
                page_index=kn.page_index,
                bbox=kn.bbox,
                message=issue["message"],
                details=issue.get("details", {}),
                suggested_fix=f"Add definition for Keynote '{kn.code}' to the Sheet Keynotes Legend on sheet '{kn.sheet_number}'.",
            ))
        return findings

    @staticmethod
    def audit_keynote_reconciliation(graph_store: BaseGraphStore) -> List[AuditFinding]:
        """
        Bidirectional Keynote and Legend reconciliation:
        1. Keynotes on plan missing from legend -> KEYNOTE_MISSING_FROM_LEGEND (Error)
        2. Keynotes defined in legend but never placed on plan -> KEYNOTE_UNUSED (Warning)
        """
        findings: List[AuditFinding] = []
        reconciled = graph_store.find_keynote_reconciliation()

        # 1. Orphaned keynotes
        for idx, kn in enumerate(reconciled.get("orphaned_keynotes", []), start=1):
            findings.append(AuditFinding(
                id=f"ERR-KEYNOTE-{idx:03d}",
                category=AuditCategory.KEYNOTE_MISSING_FROM_LEGEND,
                severity=AuditSeverity.ERROR,
                sheet_number=kn.sheet_number,
                page_index=kn.page_index,
                bbox=kn.bbox,
                message=f"Keynote '{kn.code}' on Sheet '{kn.sheet_number}' has no definition in the Keynotes Legend.",
                details={"code": kn.code, "sheet_number": kn.sheet_number},
                suggested_fix=f"Add definition for Keynote '{kn.code}' to the Sheet Keynotes Legend on sheet '{kn.sheet_number}'.",
            ))

        # 2. Unused legend items
        for idx, item in enumerate(reconciled.get("unused_legend_items", []), start=1):
            findings.append(AuditFinding(
                id=f"WARN-KEYNOTE-UNUSED-{idx:03d}",
                category=AuditCategory.KEYNOTE_UNUSED,
                severity=AuditSeverity.WARNING,
                sheet_number=item.sheet_number,
                page_index=item.page_index or 0,
                bbox=item.bbox,
                message=f"Keynote '{item.code}' ({item.description}) is defined in legend on Sheet '{item.sheet_number}' but is never placed on the plan.",
                details={"code": item.code, "description": item.description, "sheet_number": item.sheet_number},
                suggested_fix=f"Verify if Keynote '{item.code}' is needed on Sheet '{item.sheet_number}', or remove from legend.",
            ))

        return findings
