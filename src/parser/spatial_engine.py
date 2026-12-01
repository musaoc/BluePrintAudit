"""
Spatial PDF Parser using PyMuPDF (fitz).
Extracts sheet title blocks, drawing details, cross-reference callouts, door tags, and keynotes
with exact spatial coordinates.
"""

import re
import math
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple, Set
import pymupdf

from src.models import (
    Sheet, Detail, Callout, DoorTag, Keynote, LegendItem, BoundingBox
)


class SpatialPDFParser:
    """
    High-performance vector PDF parser for construction drawings.
    Leverages PyMuPDF spatial text spans and vector geometries.
    """

    # Regex for architectural/structural/MEP sheet numbers: e.g. A-101, S-201, M-301, G-001, LP001, SD101, FAD101
    SHEET_NUM_REGEX = re.compile(r"\b([A-Z]{1,3}-?[0-9]{3}[A-Z]?)\b", re.IGNORECASE)

    # Regex for detail callouts: e.g. '3/A-501', '1 / S-201', 'DET 2/A-501', '1/SD101'
    CALLOUT_REGEX = re.compile(
        r"(?:DET(?:AIL)?\.?\s*)?([0-9A-Z]{1,3})\s*[/–]\s*([A-Z]{1,3}-?[0-9]{3}[A-Z]?)",
        re.IGNORECASE
    )

    # Regex for detail headers on detail sheets: e.g. "1 / A-501", "DETAIL 2", "SECTION 3"
    DETAIL_HEADER_REGEX = re.compile(
        r"(?:DETAIL|SECTION|PLAN|ELEVATION)\s+([0-9A-Z]{1,3})\b",
        re.IGNORECASE
    )

    # Regex for CSI MasterFormat / Keynote codes: e.g. '08.10', '07.21.00', '03.30'
    KEYNOTE_CODE_REGEX = re.compile(r"\b(\d{2}\.\d{2}(?:\.\d{2})?)\b")

    # Regex for exact sheet codes: e.g. 'S-112', 'A-501', 'SD101'
    EXACT_SHEET_CODE_REGEX = re.compile(r"^[A-Z]{1,3}-?[0-9]{3}[A-Z]?$", re.IGNORECASE)

    # Regex for detail ID inside callout bubbles or detail title bubbles: e.g. 'H1', 'A1', '1', '24'
    DETAIL_ID_REGEX = re.compile(r"^[A-Z][0-9]{1,2}$|^[0-9]{1,2}[A-Z]?$", re.IGNORECASE)

    # Regex for door tags on floor plans: e.g. '101', '102A', 'D-101'
    DOOR_TAG_REGEX = re.compile(r"\b([1-9][0-9]{2}[A-Z]?|D-[0-9]{2,3})\b")

    # Patterns indicating negative zoning (stamps, scale bars, key plans, legends)
    NEGATIVE_KEYWORDS = [
        "REGISTERED ARCHITECT", "LICENSED ARCHITECT", "PROFESSIONAL ENGINEER",
        "CERTIFICATE OF AUTHORIZATION", "EXPIRES", "STATE OF", "SEAL",
        "KEY PLAN", "GRAPHIC SCALE", "SCALE: 1\"=", "SCALE: 3/16\"=",
        "MATERIALS LEGEND", "SYMBOLS LEGEND", "ABBREVIATIONS",
        "WALL SECTION CUT MARK", "BUILDING SECTION CUT MARK", "DETAIL MARK"
    ]

    def __init__(self, pdf_path: str):
        self.pdf_path = Path(pdf_path)
        if not self.pdf_path.exists():
            raise FileNotFoundError(f"PDF not found: {pdf_path}")
        self.doc = pymupdf.open(str(self.pdf_path))

    def close(self):
        self.doc.close()

    def parse_all(self) -> Dict[str, Any]:
        """
        Parse all sheets in the document and return extracted entities.
        """
        sheets: List[Sheet] = []
        details: List[Detail] = []
        callouts: List[Callout] = []
        door_tags: List[DoorTag] = []
        keynotes: List[Keynote] = []
        legend_items: List[LegendItem] = []

        for page_idx in range(len(self.doc)):
            page = self.doc[page_idx]

            # 1. Parse Sheet Info (Title Block)
            sheet = self._extract_sheet_info(page, page_idx)
            sheets.append(sheet)

            # 2. Parse Details on this sheet
            sheet_details = self._extract_details(page, sheet.sheet_number, page_idx)
            details.extend(sheet_details)

            # 3. Parse Callouts (referencing other details)
            sheet_callouts = self._extract_callouts(page, sheet.sheet_number, page_idx)
            callouts.extend(sheet_callouts)

            # 4. Parse Door Tags (if architectural plan sheet)
            sh_num = sheet.sheet_number.upper()
            if sh_num.startswith("A-1") or sh_num.startswith("AD1") or "PLAN" in sheet.title.upper():
                sheet_door_tags = self._extract_door_tags(page, sheet.sheet_number, page_idx)
                door_tags.extend(sheet_door_tags)

            # 5. Parse Keynotes & Legend
            sheet_keynotes, sheet_legend = self._extract_keynotes_and_legend(page, sheet.sheet_number, page_idx)
            keynotes.extend(sheet_keynotes)
            legend_items.extend(sheet_legend)

        return {
            "sheets": sheets,
            "details": details,
            "callouts": callouts,
            "door_tags": door_tags,
            "keynotes": keynotes,
            "legend_items": legend_items,
        }

    def _extract_sheet_info(self, page: pymupdf.Page, page_idx: int) -> Sheet:
        """
        Extract sheet number, title, and revision from the title block using anchor detection.
        Works across all paper sizes and page rotations (0, 90, 180, 270).
        """
        rect = page.rect
        width, height = rect.width, rect.height
        words = page.get_text("words")

        sheet_number = f"PAGE-{page_idx + 1}"
        sheet_title = "UNTITLED SHEET"
        revision = "0"
        title_bbox = BoundingBox(x0=width * 0.7, y0=height * 0.8, x1=width, y1=height)

        # 1. Look for explicit 'SHEET ID', 'SHEET NO', 'SHEET NUMBER' anchor words
        sheet_anchors = []
        for idx, w in enumerate(words):
            word_text = w[4].upper()
            if word_text == "SHEET" and idx + 1 < len(words):
                next_word = words[idx + 1][4].upper()
                if next_word in ("ID", "NO.", "NUMBER", "NO"):
                    sheet_anchors.append(w)

        # Collect candidate words matching standard construction sheet patterns
        candidates = [w for w in words if self.SHEET_NUM_REGEX.fullmatch(w[4].upper())]
        # Exclude license stamp IDs like A08515 (starts with A followed by 5 digits)
        candidates = [c for c in candidates if not re.match(r"^[A-Z]\d{5}$", c[4].upper())]

        if sheet_anchors and candidates:
            # Anchor found: pick candidate closest to anchor
            ax0, ay0 = sheet_anchors[0][0], sheet_anchors[0][1]
            candidates.sort(key=lambda c: math.hypot(c[0] - ax0, c[1] - ay0))
            best_cand = candidates[0]
            sheet_number = best_cand[4].upper()
            title_bbox = BoundingBox(x0=best_cand[0], y0=best_cand[1], x1=best_cand[2], y1=best_cand[3])
        elif candidates:
            # Fallback: prefer candidate closest to bottom-right of page
            candidates.sort(key=lambda c: (c[2] + c[3]), reverse=True)
            best_cand = candidates[0]
            sheet_number = best_cand[4].upper()
            title_bbox = BoundingBox(x0=best_cand[0], y0=best_cand[1], x1=best_cand[2], y1=best_cand[3])

        # 2. Extract sheet title and revision
        text_page = page.get_text("dict")
        all_lines = []
        for block in text_page.get("blocks", []):
            if "lines" in block:
                for line in block["lines"]:
                    line_text = " ".join(s["text"] for s in line.get("spans", [])).strip()
                    if line_text:
                        all_lines.append((line_text, line["bbox"]))

        # Look for revision
        for l_text, _ in all_lines:
            rev_match = re.search(r"\b(?:REV|REVISION)[:\s]*([0-9A-Z]+)\b", l_text, re.IGNORECASE)
            if rev_match:
                revision = rev_match.group(1)
                break

        # Look for sheet title in title block area
        for l_text, l_bbox in all_lines:
            up = l_text.upper()
            if any(kw in up for kw in ["PLAN", "ELEVATION", "SECTION", "SCHEDULE", "DETAIL", "COVER", "INDEX", "REQUIREMENTS", "NOTES"]):
                if not self.SHEET_NUM_REGEX.search(l_text) and len(l_text) > 4:
                    if not any(neg in up for neg in ["GENERAL STRUCTURAL NOTES", "GENERAL NOTES", "STRUCTURAL NOTES", "ARCHITECTURAL NOTES"]):
                        sheet_title = l_text
                        break

        # Determine discipline
        discipline = "Architectural"
        prefix = sheet_number.upper()
        if prefix.startswith("S-") or prefix.startswith("SD"):
            discipline = "Structural"
        elif prefix.startswith("M-") or prefix.startswith("MD") or prefix.startswith("E-") or prefix.startswith("ED"):
            discipline = "MEP"
        elif prefix.startswith("P-") or prefix.startswith("PD") or prefix.startswith("FP") or prefix.startswith("FA"):
            discipline = "Plumbing / Fire Protection"
        elif prefix.startswith("G-") or prefix.startswith("GC"):
            discipline = "General"
        elif prefix.startswith("C-") or prefix.startswith("CD") or prefix.startswith("CS"):
            discipline = "Civil"
        elif prefix.startswith("LP") or prefix.startswith("L-"):
            discipline = "Life Safety"

        return Sheet(
            sheet_number=sheet_number,
            title=sheet_title,
            revision=revision,
            page_index=page_idx,
            discipline=discipline,
            bbox=title_bbox
        )

    def _is_in_negative_zone(self, text: str, bbox: Tuple[float, float, float, float], page: pymupdf.Page) -> bool:
        """Check if an element falls within stamps, key plans, scale bars, or sample symbol legends."""
        # 1. Text contains negative keyword
        up_text = text.upper()
        if any(kw in up_text for kw in self.NEGATIVE_KEYWORDS):
            return True

        # 2. Check surrounding text within 50pt of bbox for negative zoning
        clip_rect = pymupdf.Rect(bbox[0] - 50, bbox[1] - 50, bbox[2] + 50, bbox[3] + 50)
        surrounding = page.get_text("text", clip=clip_rect).upper()
        if any(kw in surrounding for kw in self.NEGATIVE_KEYWORDS):
            return True

        return False

    def _extract_details(self, page: pymupdf.Page, current_sheet: str, page_idx: int) -> List[Detail]:
        """
        Extract defined detail sections on detail sheets (e.g. A-501, S-112).
        """
        details: List[Detail] = []
        text_page = page.get_text("dict")
        seen_detail_nums = set()

        for block in text_page.get("blocks", []):
            if "lines" in block:
                for line in block["lines"]:
                    line_text = " ".join(s["text"] for s in line.get("spans", [])).strip()
                    # 1. Check for "DETAIL 1", "SECTION 2", etc.
                    match = self.DETAIL_HEADER_REGEX.search(line_text)
                    if match:
                        detail_num = match.group(1).upper()
                        if detail_num not in seen_detail_nums:
                            seen_detail_nums.add(detail_num)
                            b = line["bbox"]
                            details.append(Detail(
                                detail_number=detail_num,
                                sheet_number=current_sheet,
                                title=line_text,
                                bbox=BoundingBox(x0=b[0], y0=b[1], x1=b[2], y1=b[3]),
                                page_index=page_idx
                            ))
                    else:
                        # 2. Check for detail title format e.g. "1 / A-501" placed as a detail title banner
                        callout_match = self.CALLOUT_REGEX.search(line_text)
                        if callout_match:
                            det_num, sheet_ref = callout_match.groups()
                            # If it references its own sheet, it's a detail title!
                            if sheet_ref.upper() == current_sheet.upper():
                                det_num = det_num.upper()
                                if det_num not in seen_detail_nums:
                                    seen_detail_nums.add(det_num)
                                    b = line["bbox"]
                                    details.append(Detail(
                                        detail_number=det_num,
                                        sheet_number=current_sheet,
                                        title=line_text,
                                        bbox=BoundingBox(x0=b[0], y0=b[1], x1=b[2], y1=b[3]),
                                        page_index=page_idx
                                    ))
                        else:
                            # 3. Check for standalone detail title bubbles (e.g. 'H1', 'A1') with prominent font size (>= 14pt)
                            for span in line.get("spans", []):
                                st = span["text"].strip()
                                if span.get("size", 0) >= 14.0 and self.DETAIL_ID_REGEX.fullmatch(st):
                                    det_num = st.upper()
                                    b = span["bbox"]
                                    if b[0] < page.rect.width * 0.85 and det_num not in seen_detail_nums:
                                        seen_detail_nums.add(det_num)
                                        details.append(Detail(
                                            detail_number=det_num,
                                            sheet_number=current_sheet,
                                            title=line_text or det_num,
                                            bbox=BoundingBox(x0=b[0], y0=b[1], x1=b[2], y1=b[3]),
                                            page_index=page_idx
                                        ))
        return details

    def _extract_callouts(self, page: pymupdf.Page, current_sheet: str, page_idx: int) -> List[Callout]:
        """
        Extract detail callouts that reference details on other sheets.
        Combines inline regex matches ('1/A-501') with 2D spatial stacked callout bubbles
        (Detail code stacked directly above Sheet code inside CAD circle bubbles).
        Filters out negative zones (symbols legend, key plans, stamps, scale bars, CAD file path margins).
        """
        callouts: List[Callout] = []
        seen_callout_keys = set()

        # Cover, general notes, symbol legends, and sheet index pages do not contain outgoing detail callouts
        up_sh = current_sheet.upper()
        if up_sh in ("G-001", "G-002", "G-003") or "COVER" in up_sh or "INDEX" in up_sh or "LEGEND" in up_sh:
            return []

        text_page = page.get_text("dict")

        # 1. Inline callouts (e.g. '1/A-501', '3/CS501')
        for block in text_page.get("blocks", []):
            if "lines" in block:
                for line in block["lines"]:
                    for span in line.get("spans", []):
                        text = span["text"].strip()
                        # Callout bubbles are concise (e.g. '1/A-501', '3/CS501'). Reject long strings or CAD file path stamps
                        if len(text) > 35:
                            continue

                        up = text.upper()
                        if any(neg in up for neg in ["AUTODESK", "DOCS://", "HTTP://", "HTTPS://", ".RVT", ".DWG", "C:\\", "FILE PATH", "PROJECT NAME"]):
                            continue

                        match = self.CALLOUT_REGEX.search(text)
                        if match:
                            target_det, target_sh = match.groups()
                            target_sh = target_sh.upper()
                            b = span["bbox"]

                            # If target is this sheet itself, it's a detail title banner, not an outgoing callout
                            if target_sh == current_sheet.upper():
                                continue

                            # Filter out graphic scales and stamps
                            if self._is_in_negative_zone(text, b, page):
                                continue

                            key = (target_sh, target_det.upper(), int(b[0] / 15), int(b[1] / 15))
                            seen_callout_keys.add(key)

                            callouts.append(Callout(
                                raw_text=text,
                                source_sheet=current_sheet,
                                target_detail=target_det,
                                target_sheet=target_sh,
                                bbox=BoundingBox(x0=b[0], y0=b[1], x1=b[2], y1=b[3]),
                                page_index=page_idx
                            ))

        # 2. 2D Spatial Proximity: Circular Callout Bubbles where Detail is stacked above Sheet
        words = page.get_text("words")
        sheet_words = []
        detail_words = []

        for w in words:
            clean = w[4].strip("()[]{},;'\"")
            # Sheet candidate
            if self.EXACT_SHEET_CODE_REGEX.fullmatch(clean):
                if clean.upper() != current_sheet.upper() and w[0] < page.rect.width * 0.85:
                    if not self._is_in_negative_zone(clean, (w[0], w[1], w[2], w[3]), page):
                        sheet_words.append((w, clean.upper()))
            elif self.DETAIL_ID_REGEX.fullmatch(clean):
                if w[0] < page.rect.width * 0.85:
                    detail_words.append((w, clean.upper()))

        for sw, sh_code in sheet_words:
            sw_cx = (sw[0] + sw[2]) / 2
            sw_top = sw[1]

            best_dw = None
            best_det = None
            best_dist = 999.0

            for dw, det_code in detail_words:
                dw_cx = (dw[0] + dw[2]) / 2
                dw_bot = dw[3]
                dx = abs(dw_cx - sw_cx)
                dy = sw_top - dw_bot  # positive when detail is above sheet

                # Horizontally centered within 25pt, vertically stacked within 45pt
                if dx < 25.0 and -5.0 <= dy < 45.0:
                    dist = math.hypot(dx, dy)
                    if dist < best_dist:
                        best_dist = dist
                        best_dw = dw
                        best_det = det_code

            if best_dw:
                raw = f"{best_det}/{sh_code}"
                b = (
                    min(best_dw[0], sw[0]) - 4.0,
                    min(best_dw[1], sw[1]) - 4.0,
                    max(best_dw[2], sw[2]) + 4.0,
                    max(best_dw[3], sw[3]) + 4.0
                )
                target_detail = best_det
            else:
                raw = sh_code
                b = (sw[0] - 4.0, sw[1] - 4.0, sw[2] + 4.0, sw[3] + 4.0)
                target_detail = None

            key = (sh_code, (target_detail or "").upper(), int(b[0] / 15), int(b[1] / 15))
            if key not in seen_callout_keys:
                seen_callout_keys.add(key)
                callouts.append(Callout(
                    raw_text=raw,
                    source_sheet=current_sheet,
                    target_detail=target_detail,
                    target_sheet=sh_code,
                    bbox=BoundingBox(x0=b[0], y0=b[1], x1=b[2], y1=b[3]),
                    page_index=page_idx
                ))

        return callouts

    def _extract_door_tags(self, page: pymupdf.Page, current_sheet: str, page_idx: int) -> List[DoorTag]:
        """
        Extract door tags from architectural floor plans.
        Filters out sheet numbers and legend text.
        """
        door_tags: List[DoorTag] = []
        text_page = page.get_text("dict")
        seen_tags = set()

        for block in text_page.get("blocks", []):
            if "lines" in block:
                for line in block["lines"]:
                    for span in line.get("spans", []):
                        text = span["text"].strip()
                        if self.DOOR_TAG_REGEX.fullmatch(text):
                            tag_id = text
                            if tag_id not in seen_tags and not self.SHEET_NUM_REGEX.fullmatch(tag_id):
                                seen_tags.add(tag_id)
                                b = span["bbox"]
                                door_tags.append(DoorTag(
                                    tag_id=tag_id,
                                    sheet_number=current_sheet,
                                    bbox=BoundingBox(x0=b[0], y0=b[1], x1=b[2], y1=b[3]),
                                    page_index=page_idx
                                ))
        return door_tags

    def _extract_keynotes_and_legend(
        self, page: pymupdf.Page, current_sheet: str, page_idx: int
    ) -> Tuple[List[Keynote], List[LegendItem]]:
        """
        Extract keynote tags from drawing body and definitions from the keynote legend.
        Supports both CSI MasterFormat decimal codes (e.g. '08.10') and
        sheet-specific numeric keynotes (e.g. '1', '2', '3', '4', '5' under 'DEMO PLAN KEY NOTES').
        """
        keynotes: List[Keynote] = []
        legend_items: List[LegendItem] = []
        text_page = page.get_text("dict")

        # 1. Identify legend header block(s)
        legend_header_bboxes = []
        for block in text_page.get("blocks", []):
            if "lines" in block:
                block_text = " ".join(s["text"] for l in block["lines"] for s in l.get("spans", [])).upper()
                if any(kw in block_text for kw in ["KEY NOTE", "KEYNOTE", "KEY NOTES", "KEYNOTES", "SHEET KEYNOTE"]):
                    legend_header_bboxes.append(block["bbox"])

        legend_codes = set()
        seen_legend_codes = set()

        if legend_header_bboxes:
            hx0, hy0, hx1, hy1 = legend_header_bboxes[0]
            # Search nearby blocks (sidebar) for legend entries
            for block in text_page.get("blocks", []):
                if "lines" not in block:
                    continue
                bx0, by0, bx1, by1 = block["bbox"]
                # Must be horizontally aligned with the legend sidebar and at or below header
                if (abs(bx0 - hx0) < 350 or abs(bx1 - hx1) < 350) and by0 >= hy0 - 30:
                    lines = block["lines"]
                    for idx_l, line in enumerate(lines):
                        spans = line.get("spans", [])
                        if not spans:
                            continue
                        first_text = spans[0]["text"].strip()
                        line_text = " ".join(s["text"] for s in spans).strip()

                        # Match numeric code "1." or "1" or CSI code "08.10"
                        m = re.match(r"^(\d{1,3}|\d{2}\.\d{2}(?:\.\d{2})?)\.?$", first_text)
                        if m:
                            code = m.group(1)
                            if len(spans) > 1:
                                desc = " ".join(s["text"] for s in spans[1:]).strip()
                            elif idx_l + 1 < len(lines):
                                desc = " ".join(s["text"] for s in lines[idx_l + 1].get("spans", [])).strip()
                            else:
                                desc = ""

                            if len(desc) >= 3 and code not in seen_legend_codes:
                                seen_legend_codes.add(code)
                                b = line["bbox"]
                                legend_items.append(LegendItem(
                                    code=code,
                                    sheet_number=current_sheet,
                                    description=desc,
                                    bbox=BoundingBox(x0=b[0], y0=b[1], x1=b[2], y1=b[3]),
                                    page_index=page_idx
                                ))
                                legend_codes.add(code)
                        else:
                            m2 = re.match(r"^(\d{1,3}|\d{2}\.\d{2}(?:\.\d{2})?)\.\s*(.+)$", line_text)
                            if m2:
                                code, desc = m2.groups()
                                desc = desc.strip()
                                if len(desc) >= 3 and code not in seen_legend_codes:
                                    seen_legend_codes.add(code)
                                    b = line["bbox"]
                                    legend_items.append(LegendItem(
                                        code=code,
                                        sheet_number=current_sheet,
                                        description=desc,
                                        bbox=BoundingBox(x0=b[0], y0=b[1], x1=b[2], y1=b[3]),
                                        page_index=page_idx
                                    ))
                                    legend_codes.add(code)

        # 2. Extract keynotes placed on the floor plan body
        min_leg_x = (min(h[0] for h in legend_header_bboxes) - 50) if legend_header_bboxes else 1800.0

        for block in text_page.get("blocks", []):
            if "lines" not in block:
                continue
            bx0, by0, bx1, by1 = block["bbox"]
            # Skip legend sidebar on the right
            if bx0 >= min_leg_x:
                continue

            for line in block["lines"]:
                for span in line.get("spans", []):
                    text = span["text"].strip()
                    is_match = False
                    code_found = None

                    if legend_codes and text in legend_codes:
                        sb = span["bbox"]
                        # Filter out grid axis labels at margins (e.g. y < 60 or x < 180)
                        if sb[1] > 60 and sb[0] > 180:
                            is_match = True
                            code_found = text
                    elif self.KEYNOTE_CODE_REGEX.fullmatch(text):
                        is_match = True
                        code_found = text

                    if is_match and code_found:
                        b = span["bbox"]
                        keynotes.append(Keynote(
                            code=code_found,
                            sheet_number=current_sheet,
                            bbox=BoundingBox(x0=b[0], y0=b[1], x1=b[2], y1=b[3]),
                            page_index=page_idx
                        ))

        return keynotes, legend_items

