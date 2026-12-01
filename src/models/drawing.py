"""
Domain models for construction drawing entities: Sheets, Details, Callouts, and Keynotes.
"""

from typing import Optional, List
from pydantic import BaseModel, Field
from src.models.geometry import BoundingBox


class Sheet(BaseModel):
    """Represents a single drawing sheet (page) in the drawing set."""
    sheet_number: str = Field(..., description="Unique sheet identifier, e.g. 'A-101'")
    title: str = Field(..., description="Sheet title, e.g. 'FIRST FLOOR PLAN'")
    revision: str = Field(default="0", description="Revision code/number, e.g. '1', 'Rev A'")
    page_index: int = Field(..., description="0-based page index in the PDF document")
    discipline: str = Field(default="Architectural", description="Discipline (Architectural, Structural, MEP)")
    bbox: Optional[BoundingBox] = Field(default=None, description="Title block coordinate region")


class Detail(BaseModel):
    """Represents a specific architectural/structural detail located on a sheet."""
    detail_number: str = Field(..., description="Detail identifier on sheet, e.g. '1', '3', 'A'")
    sheet_number: str = Field(..., description="Parent sheet number where detail is drawn")
    title: str = Field(default="", description="Detail title, e.g. 'EXTERIOR WALL SECTION'")
    scale: Optional[str] = Field(default=None, description="Scale string, e.g. '1/4\" = 1'-0\"'")
    bbox: Optional[BoundingBox] = Field(default=None, description="Detail title/boundary bounding box")
    page_index: int = Field(default=0, description="0-based page index")
    referencing_callouts: List[str] = Field(default_factory=list, description="IDs/raw strings of callouts pointing here")


class Callout(BaseModel):
    """
    Represents a cross-reference callout bubble on a drawing,
    pointing from a host sheet to a target detail on a target sheet.
    Example: '3/A-501' (Detail 3 on Sheet A-501).
    """
    raw_text: str = Field(..., description="Original raw callout string, e.g. '3/A-501'")
    source_sheet: str = Field(..., description="Sheet number where this callout appears")
    target_detail: Optional[str] = Field(default=None, description="Target detail number being referenced, e.g. '3' or None for sheet-level callouts")
    target_sheet: str = Field(..., description="Target sheet number being referenced, e.g. 'A-501'")
    bbox: BoundingBox = Field(..., description="Bounding box of the callout symbol on the source sheet")
    page_index: int = Field(..., description="Page index where callout is located")
    is_verified: bool = Field(default=False, description="True if target sheet and detail both exist")
    target_page_index: Optional[int] = Field(default=None, description="Resolved 0-based page index of target sheet")
    target_detail_bbox: Optional[BoundingBox] = Field(default=None, description="Resolved bounding box of target detail")


class Keynote(BaseModel):
    """Represents a numbered keynote tag bubble on a drawing sheet."""
    code: str = Field(..., description="Keynote code, e.g. '08.10' or '1'")
    sheet_number: str = Field(..., description="Sheet where keynote is placed")
    bbox: BoundingBox = Field(..., description="Coordinates of keynote bubble")
    page_index: int = Field(..., description="Page index")
    is_valid: bool = Field(default=False, description="True if keynote matches definition in sheet legend")


class LegendItem(BaseModel):
    """Represents a keynote or symbol definition in the sheet legend."""
    code: str = Field(..., description="Keynote code, e.g. '08.10'")
    sheet_number: str = Field(..., description="Sheet where this legend item is defined")
    description: str = Field(..., description="Specification or description text")
    bbox: Optional[BoundingBox] = Field(default=None, description="Coordinates of legend row/badge")
    page_index: Optional[int] = Field(default=None, description="Page index of legend")
    usage_count: int = Field(default=0, description="Number of times this keynote appears on the drawing")


class SheetIndexItem(BaseModel):
    """Represents an entry in the master Sheet Index table (Cover/General sheet)."""
    sheet_number: str = Field(..., description="Indexed sheet number, e.g. 'A-101'")
    title: str = Field(..., description="Indexed sheet title, e.g. 'FIRST FLOOR PLAN'")
    revision: str = Field(default="0", description="Indexed revision number")
    page_index: Optional[int] = Field(default=None, description="Page index where index table is located")
    bbox: Optional[BoundingBox] = Field(default=None, description="Bounding box of sheet number in the index table")
    target_page_index: Optional[int] = Field(default=None, description="0-based page index where this sheet lives in the PDF")
