"""
Domain models for construction schedules: Door Tags and Door Schedule Items.
"""

from typing import Optional
from pydantic import BaseModel, Field
from src.models.geometry import BoundingBox


class DoorTag(BaseModel):
    """
    Represents a door tag symbol on a floor plan sheet.
    Example: '101', 'D-102'.
    """
    tag_id: str = Field(..., description="Door tag identifier, e.g. '101' or 'D-102'")
    sheet_number: str = Field(..., description="Floor plan sheet where tag is placed")
    bbox: BoundingBox = Field(..., description="Coordinates of door tag bubble on the sheet")
    page_index: int = Field(..., description="0-based page index")


class DoorScheduleItem(BaseModel):
    """
    Represents a single row in the master Door Schedule table.
    """
    door_number: str = Field(..., description="Door number, e.g. '101'")
    sheet_number: str = Field(..., description="Sheet where schedule is located, e.g. 'A-601'")
    width: Optional[str] = Field(default=None, description="Door width, e.g. '3'-0\"'")
    height: Optional[str] = Field(default=None, description="Door height, e.g. '7'-0\"'")
    door_type: Optional[str] = Field(default=None, description="Door type, e.g. 'Flush Wood', 'HM'")
    fire_rating: Optional[str] = Field(default=None, description="Fire rating, e.g. '20 MIN', '90 MIN'")
    frame_material: Optional[str] = Field(default=None, description="Frame material, e.g. 'HM', 'Aluminum'")
    remarks: Optional[str] = Field(default=None, description="General remarks")
