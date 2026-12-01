"""
Table and schedule extractor with spatial boundary isolation and smart fallback.
Extracts structured Sheet Index tables and Door/Window Schedules from drawing sets
in milliseconds using PyMuPDF spatial column extraction and targeted pdfplumber analysis.
Includes Gemini Flash AI fallback for ambiguous or non-standard table layouts.
"""

import re
from pathlib import Path
from typing import List, Dict, Any, Optional
import pymupdf
import pdfplumber

from src.models import SheetIndexItem, DoorScheduleItem, BoundingBox
from src.llm import GeminiClient


class TableScheduleParser:
    """
    Extracts tabular data from architectural PDF drawings with spatial isolation,
    sub-second targeted page analysis, and Gemini LLM fallback.
    """

    SHEET_PATTERN = re.compile(r"^[A-Z]{1,3}-?[0-9]{3}[A-Z]?$")

    def __init__(self, pdf_path: str, llm_client: Optional[GeminiClient] = None):
        self.pdf_path = Path(pdf_path)
        if not self.pdf_path.exists():
            raise FileNotFoundError(f"PDF not found: {pdf_path}")
        self.llm = llm_client

    def parse_tables(self) -> Dict[str, Any]:
        """
        Scan drawing set for sheet index tables and door schedule tables.
        Uses targeted fast filtering to run in sub-second time.
        """
        doc = pymupdf.open(str(self.pdf_path))
        num_pages = len(doc)

        sheet_index_items: List[SheetIndexItem] = []
        door_schedule_items: List[DoorScheduleItem] = []

        # 1. Extract Sheet Index from candidate index pages (typically pages 1-5 or sheets with INDEX)
        candidate_index_pages = []
        candidate_door_pages = []

        for p_idx in range(num_pages):
            page = doc[p_idx]
            page_text = page.get_text().upper()

            if any(k in page_text for k in ["SHEET INDEX", "DRAWING INDEX", "INDEX OF DRAWINGS", "INDEX, SYMBOLS"]):
                candidate_index_pages.append(p_idx)
            elif p_idx < 3:
                candidate_index_pages.append(p_idx)

            if "DOOR SCHEDULE" in page_text or "DOOR & WINDOW SCHEDULE" in page_text:
                candidate_door_pages.append(p_idx)

        # Remove duplicate page indices
        candidate_index_pages = sorted(list(set(candidate_index_pages)))
        candidate_door_pages = sorted(list(set(candidate_door_pages)))

        # Process Sheet Index across candidate pages and select the master table
        best_index_items: List[SheetIndexItem] = []
        for p_idx in candidate_index_pages:
            items = self._extract_sheet_index_from_page(doc[p_idx], p_idx)
            if len(items) > len(best_index_items):
                best_index_items = items
                if len(best_index_items) > 10:
                    break  # Found master sheet index

        sheet_index_items = best_index_items

        # If heuristic extraction didn't find items but candidate pages exist, try pdfplumber table extraction
        if not sheet_index_items:
            sheet_index_items = self._extract_sheet_index_pdfplumber(candidate_index_pages)

        # AI Fallback: If still empty and Gemini is available, use Gemini Flash
        if not sheet_index_items and candidate_index_pages and self.llm and self.llm.is_available:
            sheet_index_items = self._extract_sheet_index_llm(doc[candidate_index_pages[0]], candidate_index_pages[0])

        # 2. Process Door Schedules from candidate door pages
        if candidate_door_pages:
            door_schedule_items = self._extract_door_schedules_pdfplumber(candidate_door_pages)

        doc.close()
        return {
            "sheet_index": sheet_index_items,
            "door_schedule": door_schedule_items,
        }

    def _extract_sheet_index_from_page(self, page: pymupdf.Page, page_idx: int) -> List[SheetIndexItem]:
        """
        Extract sheet index items using PyMuPDF spatial column extraction.
        Isolates table bounding box and captures exact coordinates of each sheet number.
        """
        items: List[SheetIndexItem] = []
        blocks = page.get_text("dict")["blocks"]

        # 1. Identify bounding box of the Drawing Index table
        index_header_bbox = None
        for b in blocks:
            if "lines" in b:
                for l in b["lines"]:
                    text = " ".join(s["text"] for s in l.get("spans", [])).upper()
                    if "DRAWING INDEX" in text or "SHEET INDEX" in text:
                        index_header_bbox = l["bbox"]
                        break
            if index_header_bbox:
                break

        # Table bounding box bounds
        min_x = 0
        max_x = page.rect.width
        min_y = 0
        max_y = page.rect.height

        if index_header_bbox:
            # Table is generally in the column below the header
            min_x = max(0, index_header_bbox[0] - 500)
            max_x = min(page.rect.width, index_header_bbox[2] + 600)
            min_y = max(0, index_header_bbox[1] - 50)
            max_y = page.rect.height - 100

        seen_sheets = set()
        for b in blocks:
            if "lines" in b and min_x <= b["bbox"][0] <= max_x and min_y <= b["bbox"][1] <= max_y:
                lines = b["lines"]
                for i, l in enumerate(lines):
                    for s in l.get("spans", []):
                        raw = s["text"].strip().upper()
                        if self.SHEET_PATTERN.fullmatch(raw):
                            # Exclude negative keywords or stamp numbers
                            if re.match(r"^[A-Z]\d{5}$", raw):
                                continue

                            sh_code = raw
                            if sh_code in seen_sheets:
                                continue
                            seen_sheets.add(sh_code)

                            # Determine title from other spans or next line
                            title = ""
                            other_spans = [s2["text"].strip() for s2 in l.get("spans", []) if s2 != s and s2["text"].strip()]
                            if other_spans:
                                title = " ".join(other_spans)
                            elif i + 1 < len(lines):
                                next_text = " ".join(s2["text"].strip() for s2 in lines[i + 1].get("spans", []) if s2["text"].strip())
                                if not any(self.SHEET_PATTERN.match(w.upper()) for w in next_text.split()):
                                    title = next_text

                            s_box = s["bbox"]
                            items.append(SheetIndexItem(
                                sheet_number=sh_code,
                                title=title.strip() or f"SHEET {sh_code}",
                                revision="0",
                                page_index=page_idx,
                                bbox=BoundingBox(x0=s_box[0], y0=s_box[1], x1=s_box[2], y1=s_box[3])
                            ))

        return items

    def _extract_sheet_index_pdfplumber(self, candidate_pages: List[int]) -> List[SheetIndexItem]:
        """Fallback sheet index extraction for bordered tables using pdfplumber."""
        items: List[SheetIndexItem] = []
        with pdfplumber.open(str(self.pdf_path)) as pdf:
            for p_idx in candidate_pages:
                if p_idx >= len(pdf.pages):
                    continue
                page = pdf.pages[p_idx]
                tables = page.extract_tables() or []
                for table in tables:
                    if not table or len(table) < 2:
                        continue
                    header = [str(col).strip().upper() if col else "" for col in table[0]]
                    header_str = " ".join(header)
                    if "SHEET" in header_str and any(k in header_str for k in ["TITLE", "NAME", "DESCRIPTION", "INDEX"]):
                        sheet_num_col = self._find_col_index(header, ["SHEET", "NUMBER", "NO."])
                        title_col = self._find_col_index(header, ["TITLE", "NAME", "DESCRIPTION"])
                        rev_col = self._find_col_index(header, ["REV", "REVISION"])

                        for row in table[1:]:
                            if not row:
                                continue
                            row_text = " ".join(str(c) for c in row if c).strip()
                            regex_match = re.match(r"^([A-Z]{1,3}-?[0-9]{3}[A-Z]?)\s+(.*?)(?:\s+([0-9A-Z]+))?$", row_text)
                            if regex_match and (len(row) == 1 or sheet_num_col is None):
                                s_num, s_title, s_rev = regex_match.groups()
                                items.append(SheetIndexItem(
                                    sheet_number=s_num.upper(),
                                    title=s_title.strip(),
                                    revision=s_rev or "0",
                                    page_index=p_idx
                                ))
                            elif sheet_num_col is not None and len(row) > sheet_num_col:
                                s_num = str(row[sheet_num_col] or "").strip()
                                s_title = str(row[title_col] or "").strip() if title_col is not None and len(row) > title_col else ""
                                s_rev = str(row[rev_col] or "0").strip() if rev_col is not None and len(row) > rev_col else "0"
                                if s_num and len(s_num) >= 2 and not s_num.upper().startswith("SHEET"):
                                    inline = re.match(r"^([A-Z]{1,3}-?[0-9]{3}[A-Z]?)\s+(.*?)(?:\s+([0-9A-Z]+))?$", s_num)
                                    if inline:
                                        s_num, s_title, s_rev = inline.groups()
                                    items.append(SheetIndexItem(
                                        sheet_number=s_num.upper(),
                                        title=s_title.strip() or f"SHEET {s_num.upper()}",
                                        revision=s_rev or "0",
                                        page_index=p_idx
                                    ))
                if items:
                    break
        return items

    def _extract_sheet_index_llm(self, page: pymupdf.Page, page_idx: int) -> List[SheetIndexItem]:
        """AI fallback extraction using Gemini Flash for irregular drawing index tables."""
        text = page.get_text("text")
        prompt = (
            "Extract all drawing sheets listed in the Drawing Index or Sheet Index on this page.\n"
            "Return a valid JSON array of objects with keys 'sheet_number' and 'title'.\n"
            "Example: [{\"sheet_number\": \"A-101\", \"title\": \"FIRST FLOOR PLAN\"}]\n\n"
            f"Drawing Page Text:\n{text[:4000]}"
        )
        try:
            resp = self.llm.generate(prompt)
            if resp:
                import json
                clean_json = resp.strip()
                if "```json" in clean_json:
                    clean_json = clean_json.split("```json")[1].split("```")[0].strip()
                elif "```" in clean_json:
                    clean_json = clean_json.split("```")[1].split("```")[0].strip()
                data = json.loads(clean_json)
                items = []
                for entry in data:
                    s_num = entry.get("sheet_number", "").upper()
                    if self.SHEET_PATTERN.match(s_num):
                        items.append(SheetIndexItem(
                            sheet_number=s_num,
                            title=entry.get("title", ""),
                            revision="0",
                            page_index=page_idx
                        ))
                return items
        except Exception:
            pass
        return []

    def _extract_door_schedules_pdfplumber(self, candidate_pages: List[int]) -> List[DoorScheduleItem]:
        """Extract door schedule tables strictly from detected schedule pages."""
        items: List[DoorScheduleItem] = []
        with pdfplumber.open(str(self.pdf_path)) as pdf:
            for p_idx in candidate_pages:
                if p_idx >= len(pdf.pages):
                    continue
                page = pdf.pages[p_idx]
                tables = page.extract_tables() or []
                for table in tables:
                    if not table or len(table) < 2:
                        continue
                    header = [str(col).strip().upper() if col else "" for col in table[0]]
                    header_str = " ".join(header)
                    if any(k in header_str for k in ["DOOR", "MARK", "SCHEDULE"]) and any(k in header_str for k in ["WIDTH", "SIZE", "TYPE", "FRAME", "RATING", "NO."]):
                        door_num_col = self._find_col_index(header, ["DOOR", "MARK", "NUMBER", "NO."])
                        width_col = self._find_col_index(header, ["WIDTH", "SIZE", "W"])
                        height_col = self._find_col_index(header, ["HEIGHT", "H"])
                        type_col = self._find_col_index(header, ["TYPE"])
                        fire_col = self._find_col_index(header, ["FIRE", "RATING"])

                        for row in table[1:]:
                            if not row:
                                continue
                            row_text = " ".join(str(c) for c in row if c).strip()
                            inline_door = re.match(r"^([1-9][0-9]{2}[A-Z]?|D-[0-9]{2,3})\b\s*(.*)$", row_text)
                            if inline_door and (len(row) == 1 or door_num_col is None):
                                d_num = inline_door.group(1)
                                remainder = inline_door.group(2).strip()
                                parts = remainder.split()
                                width = parts[0] if len(parts) > 0 else None
                                height = parts[1] if len(parts) > 1 else None
                                dtype = parts[2] if len(parts) > 2 else None
                                fire = " ".join(parts[3:]) if len(parts) > 3 else None
                                items.append(DoorScheduleItem(
                                    door_number=d_num,
                                    sheet_number=f"PAGE-{p_idx + 1}",
                                    width=width,
                                    height=height,
                                    door_type=dtype,
                                    fire_rating=fire,
                                ))
                            elif door_num_col is not None and len(row) > door_num_col:
                                d_num = str(row[door_num_col] or "").strip()
                                if not d_num or d_num.upper().startswith("DOOR") or d_num.upper() == "MARK":
                                    continue
                                inline_match = re.match(r"^([1-9][0-9]{2}[A-Z]?|D-[0-9]{2,3})\b", d_num)
                                if inline_match:
                                    d_num = inline_match.group(1)

                                width = str(row[width_col] or "").strip() if width_col is not None and len(row) > width_col else None
                                height = str(row[height_col] or "").strip() if height_col is not None and len(row) > height_col else None
                                dtype = str(row[type_col] or "").strip() if type_col is not None and len(row) > type_col else None
                                fire = str(row[fire_col] or "").strip() if fire_col is not None and len(row) > fire_col else None

                                items.append(DoorScheduleItem(
                                    door_number=d_num,
                                    sheet_number=f"PAGE-{p_idx + 1}",
                                    width=width,
                                    height=height,
                                    door_type=dtype,
                                    fire_rating=fire,
                                ))
        return items

    @staticmethod
    def _find_col_index(header: List[str], keywords: List[str]) -> Optional[int]:
        for idx, col in enumerate(header):
            for kw in keywords:
                if kw in col:
                    return idx
        return None
