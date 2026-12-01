"""
Domain models for QA/QC audit results, findings, and reports.
"""

from enum import Enum
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from src.models.geometry import BoundingBox


class AuditSeverity(str, Enum):
    ERROR = "ERROR"       # Critical issue (e.g. dead-end callout, unscheduled door)
    WARNING = "WARNING"   # Potential discrepancy (e.g. revision mismatch, unreferenced legend item)
    INFO = "INFO"         # Informational compliance notice


class AuditCategory(str, Enum):
    DEAD_END_CALLOUT = "DEAD_END_CALLOUT"
    REFERENCE_MISSING = "REFERENCE_MISSING"
    INCORRECT_REFERENCE_DETAIL = "INCORRECT_REFERENCE_DETAIL"
    SHEET_INDEX_MISMATCH = "SHEET_INDEX_MISMATCH"
    DOOR_SCHEDULE_SYNC = "DOOR_SCHEDULE_SYNC"
    KEYNOTE_ORPHAN = "KEYNOTE_ORPHAN"
    KEYNOTE_UNUSED = "KEYNOTE_UNUSED"
    KEYNOTE_MISSING_FROM_LEGEND = "KEYNOTE_MISSING_FROM_LEGEND"
    VALID_KEYNOTE = "VALID_KEYNOTE"
    VERIFIED_CALLOUT = "VERIFIED_CALLOUT"


class AuditFinding(BaseModel):
    """Represents a discrete audit finding detected across the drawing set."""
    id: str = Field(..., description="Unique finding ID, e.g. 'ERR-CALLOUT-001'")
    category: AuditCategory = Field(..., description="Category of the audit rule")
    severity: AuditSeverity = Field(..., description="Severity level")
    sheet_number: str = Field(..., description="Sheet where the issue is flagged")
    page_index: int = Field(..., description="0-based page index for marking up")
    bbox: Optional[BoundingBox] = Field(default=None, description="Exact coordinates to markup on PDF")
    message: str = Field(..., description="Concise human-readable explanation of error")
    details: Dict[str, Any] = Field(default_factory=dict, description="Structured metadata of finding")
    suggested_fix: str = Field(..., description="Actionable recommendation for the architect")
    rfi_draft: Optional[str] = Field(default=None, description="AI-generated contractor Request for Information (RFI) draft")


class AuditReport(BaseModel):
    """Consolidated project-wide audit report."""
    project_name: str = Field(default="Construction Drawing Audit")
    total_sheets: int = Field(default=0)
    findings: List[AuditFinding] = Field(default_factory=list)
    summary: Dict[str, int] = Field(default_factory=dict)
    generated_at: str = Field(default="")
