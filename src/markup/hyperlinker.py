"""
Interactive Native PDF Hyperlinker Engine for Construction Drawing Packages.
Generates native PDF /Link GoTo annotations for:
1. Sheet Index navigation on Cover / General sheets linking to exact target pages.
2. Cross-sheet detail callouts jumping to target detail drawings with spatial focus.
3. Bidirectional back-links on detail title headers jumping back to referring plan sheets.
"""

from typing import Dict, List, Optional
import pymupdf

from src.models import Callout, Detail, SheetIndexItem
from src.graph.base import BaseGraphStore


class BlueprintHyperlinker:
    """
    Injects high-speed native PDF /Link annotations (kind: LINK_GOTO)
    enabling seamless 1-click navigation in Bluebeam Revu, Adobe Acrobat,
    Trimble Connect, and browser PDF viewers.
    """

    def __init__(self, doc: pymupdf.Document, graph_store: BaseGraphStore):
        self.doc = doc
        self.graph = graph_store

    @staticmethod
    def _sanitize_rect(
        page: pymupdf.Page,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        min_w: float = 6.0,
        min_h: float = 6.0,
    ) -> Optional[pymupdf.Rect]:
        """Normalize coordinates, enforce minimum size, and clamp within page rect."""
        rx0 = min(float(x0), float(x1))
        ry0 = min(float(y0), float(y1))
        rx1 = max(float(x0), float(x1))
        ry1 = max(float(y0), float(y1))

        if rx1 - rx0 < min_w:
            rx1 = rx0 + min_w
        if ry1 - ry0 < min_h:
            ry1 = ry0 + min_h

        max_w = float(page.rect.width)
        max_h = float(page.rect.height)

        rx0 = max(0.0, min(max_w - min_w, rx0))
        ry0 = max(0.0, min(max_h - min_h, ry0))
        rx1 = max(rx0 + min_w, min(max_w, rx1))
        ry1 = max(ry0 + min_h, min(max_h, ry1))

        rect = pymupdf.Rect(rx0, ry0, rx1, ry1)
        rect.normalize()
        if rect.is_valid and not rect.is_empty and not rect.is_infinite:
            return rect
        return None

    def inject_sheet_index_links(self) -> int:
        """
        Create native jump links from each sheet code in the Drawing Index
        directly to its corresponding page in the PDF drawing set.
        """
        count = 0
        total_pages = len(self.doc)

        for index_num, index_item in self.graph.sheet_index.items():
            target_page_idx = self.graph.get_sheet_page_index(index_num)
            if target_page_idx is None or target_page_idx < 0 or target_page_idx >= total_pages:
                continue

            # Determine which page holds the index table
            src_page_idx = index_item.page_index
            if src_page_idx is None or src_page_idx < 0 or src_page_idx >= total_pages:
                # Default to page 0 or page 1 if unspecified
                src_page_idx = 1 if total_pages > 1 else 0

            page = self.doc[src_page_idx]

            # Bounding box for the sheet link
            link_rect = None
            if index_item.bbox:
                pad = 2.0
                link_rect = self._sanitize_rect(
                    page,
                    index_item.bbox.x0 - pad,
                    index_item.bbox.y0 - pad,
                    index_item.bbox.x1 + pad,
                    index_item.bbox.y1 + pad,
                )
            else:
                # Fallback: search for the sheet code on the index page
                words = page.get_text("words")
                matches = [w for w in words if w[4].upper() == index_num.upper()]
                if matches:
                    w = matches[0]
                    link_rect = self._sanitize_rect(page, w[0] - 2, w[1] - 2, w[2] + 2, w[3] + 2)

            if link_rect:
                link_dict = {
                    "kind": pymupdf.LINK_GOTO,
                    "page": target_page_idx,
                    "from": link_rect,
                    "to": pymupdf.Point(0, 0),
                    "zoom": 0.0,
                }
                page.insert_link(link_dict)
                count += 1

        return count

    def inject_callout_links(self) -> int:
        """
        Create native jump links for verified detail callouts (e.g. 1/A-501)
        jumping to the target sheet and centering on the referenced detail.
        """
        count = 0
        total_pages = len(self.doc)
        verified_callouts = self.graph.find_verified_callouts()

        for callout in verified_callouts:
            src_page_idx = callout.page_index
            target_page_idx = callout.target_page_index

            if src_page_idx < 0 or src_page_idx >= total_pages:
                continue
            if target_page_idx is None or target_page_idx < 0 or target_page_idx >= total_pages:
                continue

            src_page = self.doc[src_page_idx]
            pad = 2.0
            link_rect = self._sanitize_rect(
                src_page,
                callout.bbox.x0 - pad,
                callout.bbox.y0 - pad,
                callout.bbox.x1 + pad,
                callout.bbox.y1 + pad,
            )
            if not link_rect:
                continue

            # Center target view on target detail if coordinates are known
            dest_point = pymupdf.Point(0, 0)
            if callout.target_detail_bbox:
                dest_point = pymupdf.Point(
                    callout.target_detail_bbox.x0,
                    callout.target_detail_bbox.y0,
                )

            link_dict = {
                "kind": pymupdf.LINK_GOTO,
                "page": target_page_idx,
                "from": link_rect,
                "to": dest_point,
                "zoom": 0.0,
            }
            src_page.insert_link(link_dict)
            count += 1

        return count

    def inject_bidirectional_back_links(self) -> int:
        """
        Attach back-links directly to target detail title banners,
        allowing the user to click the detail header to jump back
        to the referring floor plan callout.
        """
        count = 0
        total_pages = len(self.doc)

        # Map details to referring callouts
        callout_lookup: Dict[tuple, Callout] = {}
        for c in self.graph.callouts:
            if c.target_detail:
                key = (c.target_sheet.upper(), c.target_detail.upper())
                if key not in callout_lookup:
                    callout_lookup[key] = c

        for (sheet_num, det_num), detail in self.graph.details.items():
            if not detail.bbox:
                continue
            target_callout = callout_lookup.get((sheet_num.upper(), det_num.upper()))
            if not target_callout:
                continue

            det_page_idx = detail.page_index
            back_page_idx = target_callout.page_index

            if det_page_idx < 0 or det_page_idx >= total_pages:
                continue
            if back_page_idx < 0 or back_page_idx >= total_pages:
                continue

            page = self.doc[det_page_idx]
            pad = 3.0
            header_rect = self._sanitize_rect(
                page,
                detail.bbox.x0 - pad,
                detail.bbox.y0 - pad,
                detail.bbox.x1 + pad,
                detail.bbox.y1 + pad,
            )
            if not header_rect:
                continue

            dest_point = pymupdf.Point(
                target_callout.bbox.x0,
                target_callout.bbox.y0,
            )

            link_dict = {
                "kind": pymupdf.LINK_GOTO,
                "page": back_page_idx,
                "from": header_rect,
                "to": dest_point,
                "zoom": 0.0,
            }
            page.insert_link(link_dict)
            count += 1

        return count

    def inject_all(self) -> Dict[str, int]:
        """
        Execute full hyperlink injection across the document.
        """
        index_count = self.inject_sheet_index_links()
        callout_count = self.inject_callout_links()
        backlink_count = self.inject_bidirectional_back_links()

        return {
            "index_links": index_count,
            "callout_links": callout_count,
            "back_links": backlink_count,
            "total_links": index_count + callout_count + backlink_count,
        }
