"""
Synthetic Architectural Drawing Set Generator using PyMuPDF.
Generates realistic multi-page vector drawings with deliberate injected QA/QC discrepancies:
1. Dead-end callout pointing to missing Detail 3/A-501
2. Dead-end callout pointing to missing Sheet 2/A-502
3. Door 105 on plan missing from Door Schedule
4. Door 103 in Door Schedule unplaced on floor plans
5. Keynote 09.20 on plan missing from Keynote Legend
6. Sheet A-102 unindexed or revision mismatches
"""

from pathlib import Path
from typing import Tuple
import pymupdf


class SyntheticDrawingGenerator:
    """
    Generates a realistic 4-sheet architectural drawing PDF package for testing and demo.
    """

    # Drawing sheet dimensions (Standard Arch D: 24" x 36" at 72 dpi = 1728 x 2592 or landscape 2592 x 1728)
    # Using 1200 x 800 landscape for clean, fast rendering
    PAGE_WIDTH = 1200
    PAGE_HEIGHT = 800

    def __init__(self, output_path: str = "output/sample_architectural_set.pdf"):
        self.output_path = Path(output_path)
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

    def generate(self) -> str:
        """Create the multi-sheet PDF and return its file path."""
        doc = pymupdf.open()

        # Sheet 1: Cover Sheet & Sheet Index (G-001)
        self._build_cover_sheet(doc)

        # Sheet 2: First Floor Architectural Plan (A-101)
        self._build_floor_plan_sheet(doc)

        # Sheet 3: Wall Sections & Details (A-501)
        self._build_details_sheet(doc)

        # Sheet 4: Door & Window Schedules (A-601)
        self._build_schedules_sheet(doc)

        doc.save(str(self.output_path))
        doc.close()
        return str(self.output_path)

    def _draw_sheet_border_and_title_block(
        self, page: pymupdf.Page, sheet_num: str, sheet_title: str, rev: str = "0"
    ):
        """Draw standard architectural border and title block."""
        w, h = self.PAGE_WIDTH, self.PAGE_HEIGHT

        # Outer border
        page.draw_rect(pymupdf.Rect(20, 20, w - 20, h - 20), color=(0.1, 0.1, 0.1), width=2.0)
        # Inner margin line
        page.draw_rect(pymupdf.Rect(25, 25, w - 25, h - 25), color=(0.4, 0.4, 0.4), width=0.5)

        # Title Block area (lower right: x 920 to 1175, y 640 to 775)
        tb_rect = pymupdf.Rect(920, 640, 1175, 775)
        page.draw_rect(tb_rect, color=(0.1, 0.1, 0.1), fill=(0.96, 0.96, 0.96), width=1.5)

        # Dividing lines in title block
        page.draw_line(pymupdf.Point(920, 680), pymupdf.Point(1175, 680), color=(0.3, 0.3, 0.3), width=1.0)
        page.draw_line(pymupdf.Point(920, 725), pymupdf.Point(1175, 725), color=(0.3, 0.3, 0.3), width=1.0)
        page.draw_line(pymupdf.Point(1080, 725), pymupdf.Point(1080, 775), color=(0.3, 0.3, 0.3), width=1.0)

        # Title block text
        page.insert_text(pymupdf.Point(930, 660), "PROJECT: METRO INNOVATION CENTER", fontsize=10, fontname="helv", color=(0.1, 0.1, 0.1))
        page.insert_text(pymupdf.Point(930, 705), f"TITLE: {sheet_title}", fontsize=11, fontname="helv", color=(0.1, 0.1, 0.1))
        page.insert_text(pymupdf.Point(930, 755), f"SHEET: {sheet_num}", fontsize=16, fontname="helv", color=(0, 0, 0))
        page.insert_text(pymupdf.Point(1090, 755), f"REV: {rev}", fontsize=14, fontname="helv", color=(0, 0, 0))

    def _build_cover_sheet(self, doc: pymupdf.Document):
        page = doc.new_page(width=self.PAGE_WIDTH, height=self.PAGE_HEIGHT)
        self._draw_sheet_border_and_title_block(page, "G-001", "COVER SHEET & DRAWING INDEX", rev="0")

        # Project Banner
        page.insert_text(pymupdf.Point(60, 100), "METRO INNOVATION CENTER - PHASE II", fontsize=24, fontname="helv", color=(0.05, 0.1, 0.3))
        page.insert_text(pymupdf.Point(60, 130), "ISSUED FOR CONSTRUCTION / BIDDING", fontsize=14, fontname="helv", color=(0.3, 0.3, 0.3))

        # Sheet Index Table Header
        table_top = 200
        page.insert_text(pymupdf.Point(60, table_top - 15), "SHEET INDEX", fontsize=14, fontname="helv", color=(0.1, 0.1, 0.1))

        # Table Grid
        headers = ["SHEET NUMBER", "SHEET TITLE", "REVISION"]
        col_x = [60, 220, 680, 800]

        # Draw header row
        page.draw_rect(pymupdf.Rect(col_x[0], table_top, col_x[-1], table_top + 25), fill=(0.9, 0.9, 0.9), color=(0.2, 0.2, 0.2))
        page.insert_text(pymupdf.Point(col_x[0] + 10, table_top + 17), headers[0], fontsize=10, fontname="helv")
        page.insert_text(pymupdf.Point(col_x[1] + 10, table_top + 17), headers[1], fontsize=10, fontname="helv")
        page.insert_text(pymupdf.Point(col_x[2] + 10, table_top + 17), headers[2], fontsize=10, fontname="helv")

        # Table rows (Notice: Deliberately omits A-102 and lists A-101, A-501, A-601)
        rows = [
            ("G-001", "COVER SHEET & DRAWING INDEX", "0"),
            ("A-101", "FIRST FLOOR ARCHITECTURAL PLAN", "0"),
            ("A-501", "EXTERIOR WALL SECTIONS & DETAILS", "0"),
            ("A-601", "DOOR & WINDOW SCHEDULES", "0"),
            ("A-103", "SECOND FLOOR PLAN (PHASE 2)", "0"),  # INJECTED ERROR: Listed in index, missing from set!
        ]

        curr_y = table_top + 25
        for s_num, s_title, s_rev in rows:
            page.draw_rect(pymupdf.Rect(col_x[0], curr_y, col_x[-1], curr_y + 25), color=(0.6, 0.6, 0.6), width=0.5)
            page.insert_text(pymupdf.Point(col_x[0] + 10, curr_y + 17), s_num, fontsize=10, fontname="helv")
            page.insert_text(pymupdf.Point(col_x[1] + 10, curr_y + 17), s_title, fontsize=10, fontname="helv")
            page.insert_text(pymupdf.Point(col_x[2] + 10, curr_y + 17), s_rev, fontsize=10, fontname="helv")
            curr_y += 25

        # Draw vertical grid lines
        for x in col_x:
            page.draw_line(pymupdf.Point(x, table_top), pymupdf.Point(x, curr_y), color=(0.5, 0.5, 0.5), width=0.5)

    def _build_floor_plan_sheet(self, doc: pymupdf.Document):
        page = doc.new_page(width=self.PAGE_WIDTH, height=self.PAGE_HEIGHT)
        self._draw_sheet_border_and_title_block(page, "A-101", "FIRST FLOOR ARCHITECTURAL PLAN", rev="0")

        # Plan View Title
        page.insert_text(pymupdf.Point(60, 70), "FIRST FLOOR PLAN - LEVEL 1", fontsize=16, fontname="helv", color=(0.1, 0.1, 0.1))
        page.insert_text(pymupdf.Point(60, 90), "SCALE: 1/8\" = 1'-0\"", fontsize=9, fontname="helv", color=(0.4, 0.4, 0.4))

        # Architectural walls (vector rects)
        page.draw_rect(pymupdf.Rect(80, 120, 750, 680), color=(0.1, 0.1, 0.1), width=2.0)
        # Interior corridors & rooms
        page.draw_line(pymupdf.Point(80, 380), pymupdf.Point(750, 380), color=(0.1, 0.1, 0.1), width=1.5)
        page.draw_line(pymupdf.Point(400, 120), pymupdf.Point(400, 680), color=(0.1, 0.1, 0.1), width=1.5)

        # Room names
        page.insert_text(pymupdf.Point(180, 240), "CONFERENCE ROOM 101", fontsize=11, fontname="helv", color=(0.2, 0.2, 0.2))
        page.insert_text(pymupdf.Point(520, 240), "EXECUTIVE OFFICE 102", fontsize=11, fontname="helv", color=(0.2, 0.2, 0.2))
        page.insert_text(pymupdf.Point(220, 520), "MAIN LOBBY 100", fontsize=11, fontname="helv", color=(0.2, 0.2, 0.2))
        page.insert_text(pymupdf.Point(520, 520), "BREAKROOM 105", fontsize=11, fontname="helv", color=(0.2, 0.2, 0.2))

        # Door tags (ellipses/circles with door numbers)
        self._draw_door_tag(page, 380, 260, "101")  # Valid (matches schedule)
        self._draw_door_tag(page, 420, 260, "102")  # Valid (matches schedule)
        self._draw_door_tag(page, 420, 500, "105")  # INJECTED ERROR: on plan, missing from Door Schedule!

        # Detail Callouts (bubbles with divided circle: detail on top, sheet on bottom)
        # 1. Valid Callout: 1/A-501
        self._draw_callout_symbol(page, 120, 380, "1/A-501")

        # 2. INJECTED ERROR Callout: 3/A-501 (Detail 3 does NOT exist on A-501)
        self._draw_callout_symbol(page, 650, 380, "3/A-501")

        # 3. INJECTED ERROR Callout: 2/A-502 (Sheet A-502 does NOT exist)
        self._draw_callout_symbol(page, 400, 620, "2/A-502")

        # Keynotes placed on plan
        self._draw_keynote_tag(page, 200, 180, "08.10")  # Valid (in legend)
        self._draw_keynote_tag(page, 600, 180, "09.20")  # INJECTED ERROR: not in legend!

        # Sheet Keynotes Legend on right margin
        legend_x = 800
        page.draw_rect(pymupdf.Rect(legend_x, 100, 1150, 320), color=(0.2, 0.2, 0.2), fill=(0.98, 0.98, 0.98), width=1.0)
        page.insert_text(pymupdf.Point(legend_x + 15, 125), "SHEET KEYNOTES LEGEND", fontsize=11, fontname="helv", color=(0, 0, 0))
        page.draw_line(pymupdf.Point(legend_x, 135), pymupdf.Point(1150, 135), color=(0.4, 0.4, 0.4), width=0.5)

        legend_notes = [
            ("08.10", "HOLLOW METAL DOOR & FRAME ASSEMBLY"),
            ("07.21", "EXTERIOR CAVITY WALL RIGID INSULATION"),
            ("04.20", "UNIT MASONRY VENEER AND BRICK TIES"),
        ]
        curr_y = 160
        for code, desc in legend_notes:
            page.insert_text(pymupdf.Point(legend_x + 15, curr_y), f"{code}  {desc}", fontsize=9, fontname="helv", color=(0.2, 0.2, 0.2))
            curr_y += 24

    def _build_details_sheet(self, doc: pymupdf.Document):
        page = doc.new_page(width=self.PAGE_WIDTH, height=self.PAGE_HEIGHT)
        self._draw_sheet_border_and_title_block(page, "A-501", "EXTERIOR WALL SECTIONS & DETAILS", rev="0")

        # Detail 1: Foundation Wall Section (Valid target for 1/A-501)
        self._draw_detail_box(page, 60, 80, 480, 380, "DETAIL 1", "1 / A-501 FOUNDATION SILL DETAIL", "SCALE: 1 1/2\" = 1'-0\"")

        # Detail 2: Parapet Roof Detail (Valid detail 2)
        self._draw_detail_box(page, 520, 80, 480, 380, "DETAIL 2", "2 / A-501 PARAPET FLASHING DETAIL", "SCALE: 1 1/2\" = 1'-0\"")

        # Note: We deliberately DO NOT create Detail 3 here, leaving callout 3/A-501 broken!

    def _build_schedules_sheet(self, doc: pymupdf.Document):
        page = doc.new_page(width=self.PAGE_WIDTH, height=self.PAGE_HEIGHT)
        self._draw_sheet_border_and_title_block(page, "A-601", "DOOR & WINDOW SCHEDULES", rev="0")

        # Door Schedule Table
        table_top = 100
        page.insert_text(pymupdf.Point(60, table_top - 15), "DOOR SCHEDULE", fontsize=15, fontname="helv", color=(0.1, 0.1, 0.1))

        headers = ["DOOR NO.", "WIDTH", "HEIGHT", "TYPE", "FIRE RATING"]
        col_x = [60, 180, 300, 420, 600, 780]

        # Draw header row
        page.draw_rect(pymupdf.Rect(col_x[0], table_top, col_x[-1], table_top + 25), fill=(0.9, 0.9, 0.9), color=(0.2, 0.2, 0.2))
        for idx, h in enumerate(headers):
            page.insert_text(pymupdf.Point(col_x[idx] + 10, table_top + 17), h, fontsize=9, fontname="helv")

        # Rows
        # Note: Deliberately includes 103 (unplaced), omits 105 (tagged on plan)
        rows = [
            ("101", "3'-0\"", "7'-0\"", "FLUSH WOOD", "20 MIN"),
            ("102", "3'-0\"", "7'-0\"", "HM GLAZED", "90 MIN"),
            ("103", "3'-6\"", "7'-0\"", "SOLID CORE", "NONE"),   # INJECTED ERROR: in schedule, unplaced on plan!
        ]

        curr_y = table_top + 25
        for r in rows:
            page.draw_rect(pymupdf.Rect(col_x[0], curr_y, col_x[-1], curr_y + 25), color=(0.6, 0.6, 0.6), width=0.5)
            for idx, val in enumerate(r):
                page.insert_text(pymupdf.Point(col_x[idx] + 10, curr_y + 17), val, fontsize=9, fontname="helv")
            curr_y += 25

        # Draw vertical grid lines
        for x in col_x:
            page.draw_line(pymupdf.Point(x, table_top), pymupdf.Point(x, curr_y), color=(0.5, 0.5, 0.5), width=0.5)

    def _draw_door_tag(self, page: pymupdf.Page, cx: float, cy: float, door_num: str):
        """Draw an architectural door tag hexagon/oval."""
        rect = pymupdf.Rect(cx - 16, cy - 10, cx + 16, cy + 10)
        page.draw_rect(rect, color=(0.1, 0.1, 0.6), fill=(1, 1, 1), width=1.0)
        page.insert_text(pymupdf.Point(cx - 10, cy + 4), door_num, fontsize=9, fontname="helv", color=(0.1, 0.1, 0.6))

    def _draw_callout_symbol(self, page: pymupdf.Page, cx: float, cy: float, callout_text: str):
        """Draw a cross-reference callout bubble."""
        rect = pymupdf.Rect(cx - 30, cy - 12, cx + 30, cy + 12)
        page.draw_rect(rect, color=(0.8, 0.2, 0.1), fill=(1, 0.96, 0.96), width=1.2)
        page.insert_text(pymupdf.Point(cx - 24, cy + 4), callout_text, fontsize=9, fontname="helv", color=(0.8, 0.1, 0.1))

    def _draw_keynote_tag(self, page: pymupdf.Page, cx: float, cy: float, code: str):
        """Draw a keynote tag with leader indicator."""
        rect = pymupdf.Rect(cx - 18, cy - 9, cx + 18, cy + 9)
        page.draw_rect(rect, color=(0.2, 0.5, 0.2), fill=(0.95, 1.0, 0.95), width=1.0)
        page.insert_text(pymupdf.Point(cx - 14, cy + 4), code, fontsize=8, fontname="helv", color=(0.1, 0.4, 0.1))

    def _draw_detail_box(
        self, page: pymupdf.Page, x: float, y: float, w: float, h: float,
        header: str, full_title: str, scale: str
    ):
        """Draw a detail section box with CAD-like geometry and title banner."""
        box = pymupdf.Rect(x, y, x + w, y + h)
        page.draw_rect(box, color=(0.3, 0.3, 0.3), width=1.0)

        # Title bar
        page.draw_line(pymupdf.Point(x, y + h - 40), pymupdf.Point(x + w, y + h - 40), color=(0.3, 0.3, 0.3), width=1.0)
        page.insert_text(pymupdf.Point(x + 15, y + h - 22), full_title, fontsize=11, fontname="helv", color=(0, 0, 0))
        page.insert_text(pymupdf.Point(x + 15, y + h - 8), scale, fontsize=8, fontname="helv", color=(0.4, 0.4, 0.4))

        # Sample CAD geometry lines inside detail
        page.draw_line(pymupdf.Point(x + 40, y + 60), pymupdf.Point(x + w - 40, y + 60), color=(0.2, 0.2, 0.2), width=2.0)
        page.draw_line(pymupdf.Point(x + 40, y + 140), pymupdf.Point(x + w - 40, y + 140), color=(0.4, 0.4, 0.4), width=1.0)
        page.draw_line(pymupdf.Point(x + 100, y + 60), pymupdf.Point(x + 100, y + 240), color=(0.2, 0.2, 0.2), width=1.5)
