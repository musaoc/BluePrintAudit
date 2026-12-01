"""
Audit Orchestration Engine.
Coordinates Knowledge Graph linking, deterministic verification rules, and optional LLM executive synthesis.
Includes rich verbose tracing and live status messages.
"""

from datetime import datetime
from typing import List, Optional, Callable
from src.models import (
    AuditFinding, AuditSeverity, AuditCategory, AuditReport
)
from src.graph.base import BaseGraphStore
from src.audit.rules import AuditRules
from src.llm.gemini_client import GeminiClient


class AuditEngine:
    """
    Orchestrates drawing audits against the hydrated Knowledge Graph.
    """

    def __init__(self, graph_store: BaseGraphStore, llm_client: Optional[GeminiClient] = None):
        self.graph = graph_store
        self.llm = llm_client
        self.log_callbacks: List[Callable[[str], None]] = []

    def add_log_callback(self, callback: Callable[[str], None]) -> None:
        self.log_callbacks.append(callback)
        if self.llm:
            self.llm.add_log_callback(callback)

    def _log(self, msg: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        formatted = f"[{timestamp}] [ConTech Audit] {msg}"
        try:
            print(formatted)
        except Exception:
            try:
                print(formatted.encode("ascii", "replace").decode("ascii"))
            except Exception:
                pass
        for cb in self.log_callbacks:
            try:
                cb(formatted)
            except Exception:
                pass

    def run_audit(self, project_name: str = "Construction Drawing Audit Set") -> AuditReport:
        """
        Execute full QA/QC audit across the drawing set.
        """
        self._log("Resolving and linking drawing entities in Knowledge Graph...")
        self.graph.link_entities()

        findings: List[AuditFinding] = []

        # Rule 1
        self._log("Running Rule 1: Traversing Cross-Sheet Detail Callouts...")
        callout_findings = AuditRules.audit_dead_end_callouts(self.graph, self.llm)
        findings.extend(callout_findings)
        self._log(f"-> Callout Audit completed: Found {len(callout_findings)} dead-end callout(s).")

        # Rule 2
        self._log("Running Rule 2: Verifying Master Sheet Index compliance...")
        index_findings = AuditRules.audit_sheet_index(self.graph)
        findings.extend(index_findings)
        self._log(f"-> Sheet Index Audit completed: Found {len(index_findings)} index discrepancy(ies).")

        # Rule 3
        self._log("Running Rule 3: Reconciling Floor Plan Door Tags with Door Schedule...")
        door_findings = AuditRules.audit_door_schedules(self.graph)
        findings.extend(door_findings)
        self._log(f"-> Door Schedule Audit completed: Found {len(door_findings)} schedule mismatch(es).")

        # Rule 4
        self._log("Running Rule 4: Reconciling Keynotes with Specification Legend...")
        keynote_findings = AuditRules.audit_keynote_reconciliation(self.graph)
        if not keynote_findings:
            keynote_findings = AuditRules.audit_orphaned_keynotes(self.graph)
        findings.extend(keynote_findings)
        self._log(f"-> Keynote Audit completed: Found {len(keynote_findings)} keynote discrepancy(ies).")

        # Summary calculation
        summary = {
            "total_findings": len(findings),
            "errors": sum(1 for f in findings if f.severity == AuditSeverity.ERROR),
            "warnings": sum(1 for f in findings if f.severity == AuditSeverity.WARNING),
            "info": sum(1 for f in findings if f.severity == AuditSeverity.INFO),
            "dead_end_callouts": len(callout_findings),
            "reference_missing": sum(1 for f in callout_findings if f.category == AuditCategory.REFERENCE_MISSING),
            "incorrect_reference_detail": sum(1 for f in callout_findings if f.category == AuditCategory.INCORRECT_REFERENCE_DETAIL),
            "sheet_index_mismatches": len(index_findings),
            "door_schedule_mismatches": len(door_findings),
            "keynote_orphans": len(keynote_findings),
        }

        graph_summary = self.graph.get_summary()
        total_sheets = graph_summary.get("sheets_count", 0)

        self._log(f"Audit Complete: {summary['errors']} Critical Errors, {summary['warnings']} Warnings across {total_sheets} sheets.")

        report = AuditReport(
            project_name=project_name,
            total_sheets=total_sheets,
            findings=findings,
            summary=summary,
            generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )

        return report

    def generate_executive_summary(self, report: AuditReport) -> str:
        """
        Use Gemini model cascade to synthesize an executive risk brief for project engineers.
        """
        self._log("Initiating Executive Risk Brief generation via Gemini Cascade...")

        if not self.llm or not self.llm.is_available:
            self._log("Gemini client offline; returning deterministic risk assessment.")
            return (
                f"Automated Drawing Audit identified {report.summary.get('errors', 0)} critical errors "
                f"and {report.summary.get('warnings', 0)} warnings across {report.total_sheets} sheets. "
                f"Primary risks include broken cross-sheet callouts and schedule discrepancies."
            )

        findings_brief = "\n".join(
            f"- [{f.severity.value}] {f.sheet_number}: {f.message} (Fix: {f.suggested_fix})"
            for f in report.findings[:10]
        )

        prompt = f"""
You are the Head of Pre-Construction Quality Assurance.
Review the following audit findings detected across an architectural drawing set:

Project: {report.project_name}
Total Sheets: {report.total_sheets}
Critical Errors: {report.summary.get('errors', 0)}
Warnings: {report.summary.get('warnings', 0)}

Key Findings:
{findings_brief}

Provide a concise, professional 2-paragraph Executive Risk Assessment for the General Contractor.
Highlight the primary field rework and change-order risks if these drawings are sent to tender without correction.
"""
        synthesis = self.llm.generate(prompt)
        if synthesis:
            self._log("Executive Risk Assessment generated successfully.")
            return synthesis
        else:
            self._log("All Gemini models failed. Using deterministic fallback brief.")
            return (
                f"Automated Drawing Audit identified {report.summary.get('errors', 0)} critical errors "
                f"and {report.summary.get('warnings', 0)} warnings across {report.total_sheets} sheets. "
                f"Critical field rework risks include broken detail callouts on sheet {report.findings[0].sheet_number if report.findings else 'drawings'}."
            )
