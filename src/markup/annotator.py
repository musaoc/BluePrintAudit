"""
Bluebeam-Compatible PDF Markup Generator and Visual Badge Engine using PyMuPDF (fitz).
Injects clean, compact inline vector badges matching MarkedUp.io:
- Verified (Green)
- Valid Outer Keynotes (Blue)
- Used / Unused Keynotes (Amber)
- Reference Missing / Incorrect Reference Detail (Crimson)
Preserves native PDF appearance streams (/AP) and Bluebeam Markups List metadata.
Supports optional high-fidelity PDF flattening and interactive hyperlinking.
"""

from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any
import pymupdf

from src.models import (
    AuditReport, AuditFinding, AuditSeverity, AuditCategory, Callout, Keynote, LegendItem
)
from src.graph.base import BaseGraphStore
from src.markup.hyperlinker import BlueprintHyperlinker


class BluebeamMarkupAnnotator:
    """
    Overhauled annotation engine providing compact inline vector badges,
    positive verification stamping, and interactive PDF hyperlinking.
    """

    # Curated, professional ConTech badge palette (RGB floats 0.0 - 1.0)
    COLOR_VERIFIED = (0.12, 0.58, 0.28)     # Forest Green
    COLOR_KEYNOTE_VALID = (0.15, 0.45, 0.82) # Blue
    COLOR_AMBER = (0.88, 0.52, 0.08)        # Amber / Orange
    COLOR_ERROR = (0.84, 0.16, 0.16)        # Crisp Crimson
    COLOR_INFO = (0.25, 0.55, 0.75)         # Slate Blue

    def __init__(self, source_pdf_path: str):
        self.source_path = Path(source_pdf_path)
        if not self.source_path.exists():
            raise FileNotFoundError(f"Source PDF not found: {source_pdf_path}")

    def annotate(
        self,
        report: AuditReport,
        output_pdf_path: str,
        graph_store: Optional[BaseGraphStore] = None,
        stamp_positive_verification: bool = True,
        flatten: bool = False,
    ) -> str:
        """
        Inject compact vector badges, positive verifications, and interactive hyperlinks into PDF.
        """
        doc = pymupdf.open(str(self.source_path))

        # 1. Inject Interactive Hyperlinks (Sheet Index, Detail Callouts, Bidirectional Back-Links)
        if graph_store:
            hyperlinker = BlueprintHyperlinker(doc, graph_store)
            hyperlink_stats = hyperlinker.inject_all()

        # 2. Positive Verification Stamping (Verified, Valid Outer Keynotes, Used/Unused)
        if stamp_positive_verification and graph_store:
            self._stamp_positive_verifications(doc, graph_store)

        # 3. Discrepancy Badges (Reference Missing, Incorrect Detail, Schedule Sync, Orphans)
        self._stamp_discrepancy_findings(doc, report)

        # 4. Save (with optional flattening)
        output_path = Path(output_pdf_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if flatten:
            # Flatten annotation appearances to page stream while preserving interactive links
            for page in doc:
                # Save link annotations before flattening
                links = page.get_links()
                # Bake annotations
                page.clean_contents()
                # Re-insert links if any were lost during stream cleaning
                for lnk in links:
                    if lnk.get("kind") == pymupdf.LINK_GOTO:
                        page.insert_link(lnk)

        doc.save(str(output_path), garbage=4, deflate=True)
        doc.close()
        return str(output_path)

    def _stamp_positive_verifications(self, doc: pymupdf.Document, graph_store: BaseGraphStore) -> None:
        """
        Stamp positive verification badges (Verified, Valid Outer Keynotes, Used/Unused).
        """
        total_pages = len(doc)

    @staticmethod
    def _sanitize_rect(
        page: pymupdf.Page,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        min_w: float = 8.0,
        min_h: float = 8.0,
    ) -> Optional[pymupdf.Rect]:
        """
        Normalize coordinates, enforce minimum dimensions, and clamp to page boundaries.
        Returns None if rect cannot be made valid.
        """
        rx0 = min(float(x0), float(x1))
        ry0 = min(float(y0), float(y1))
        rx1 = max(float(x0), float(x1))
        ry1 = max(float(y0), float(y1))

        if rx1 - rx0 < min_w:
            rx1 = rx0 + min_w
        if ry1 - ry0 < min_h:
            ry1 = ry0 + min_h

        # Clamp within page dimensions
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

    def _stamp_positive_verifications(self, doc: pymupdf.Document, graph_store: BaseGraphStore) -> None:
        """
        Stamp positive verification badges (Verified, Valid Outer Keynotes, Used/Unused).
        """
        total_pages = len(doc)

        # A. Stamp 'Verified' badge and blue framing box around working callout bubbles
        verified_callouts = graph_store.find_verified_callouts()
        for callout in verified_callouts:
            page_idx = callout.page_index
            if page_idx < 0 or page_idx >= total_pages:
                continue
            page = doc[page_idx]

            # 1. Blue boundary rectangle framing the callout bubble
            callout_rect = self._sanitize_rect(
                page,
                callout.bbox.x0,
                callout.bbox.y0,
                callout.bbox.x1,
                callout.bbox.y1,
                min_w=15.0,
                min_h=15.0
            )
            if callout_rect:
                r_annot = page.add_rect_annot(callout_rect)
                r_annot.set_colors(stroke=self.COLOR_VERIFIED)
                r_annot.set_border(width=1.2)
                r_annot.set_info(
                    title="MarkedUp AI Audit",
                    subject="Verified Reference",
                    content=f"Verified Reference to Sheet {callout.target_sheet}" + (f", Detail {callout.target_detail}" if callout.target_detail else "")
                )
                r_annot.update()

            # 2. Compact 'Verified' badge placed directly above the callout bubble
            badge_width = 44.0
            badge_height = 13.0
            bx0 = callout.bbox.x0
            by0 = callout.bbox.y0 - badge_height - 2.0
            if by0 < 0:
                by0 = callout.bbox.y1 + 2.0
            if bx0 + badge_width > page.rect.width:
                bx0 = max(0, callout.bbox.x1 - badge_width)

            badge_rect = self._sanitize_rect(page, bx0, by0, bx0 + badge_width, by0 + badge_height, min_w=30.0, min_h=10.0)
            if badge_rect:
                self._add_compact_badge(
                    page=page,
                    rect=badge_rect,
                    text="Verified",
                    fill_color=self.COLOR_VERIFIED,
                    subject="Verified Reference",
                    author="MarkedUp AI Audit",
                    content=f"Verified Reference: Callout '{callout.raw_text}' correctly resolves to Sheet {callout.target_sheet}" + (f", Detail {callout.target_detail}" if callout.target_detail else ".")
                )

        # B. Stamp 'Valid Outer Keynotes' and 'Used[...]' / 'Unused[...]'
        reconciliation = graph_store.find_keynote_reconciliation()

        # Valid Keynotes on plans
        for kn in reconciliation.get("valid_keynotes", []):
            page_idx = kn.page_index
            if page_idx < 0 or page_idx >= total_pages:
                continue
            page = doc[page_idx]
            badge_width = 88.0
            badge_height = 13.0
            x0 = kn.bbox.x1 + 3.0
            y0 = kn.bbox.y0
            if x0 + badge_width > page.rect.width:
                x0 = max(0, kn.bbox.x0 - badge_width - 3.0)
            badge_rect = self._sanitize_rect(page, x0, y0, x0 + badge_width, y0 + badge_height, min_w=50.0, min_h=10.0)
            if badge_rect:
                self._add_compact_badge(
                    page=page,
                    rect=badge_rect,
                    text="Valid Outer Keynotes",
                    fill_color=self.COLOR_KEYNOTE_VALID,
                    subject="Keynote Verified",
                    author="MarkedUp AI Audit",
                    content=f"Keynote '{kn.code}' matches definition in Sheet Keynotes Legend."
                )

        # Group legend items per sheet to stamp Used[1,2,3,4,5] badge and frame the legend table
        used_by_sheet: Dict[str, List[LegendItem]] = {}
        for item in reconciliation.get("used_legend_items", []):
            used_by_sheet.setdefault(item.sheet_number, []).append(item)

        for sh_num, items in used_by_sheet.items():
            if not items or items[0].page_index is None or items[0].page_index >= total_pages:
                continue
            page = doc[items[0].page_index]
            codes = [it.code for it in items]
            badge_text = f"Used[{','.join(codes)}]"
            b_width = min(140.0, max(55.0, len(badge_text) * 7.0))
            b_height = 13.0

            # Find bounding box enclosing all legend items on this sheet
            min_x = min(it.bbox.x0 for it in items if it.bbox)
            min_y = min(it.bbox.y0 for it in items if it.bbox)
            max_x = max(it.bbox.x1 for it in items if it.bbox)
            max_y = max(it.bbox.y1 for it in items if it.bbox)

            # Draw blue boundary box around the legend table matching MarkedUp.io
            leg_rect = self._sanitize_rect(page, min_x - 10, min_y - 25, max_x + 150, max_y + 10, min_w=100.0, min_h=40.0)
            if leg_rect:
                r_annot = page.add_rect_annot(leg_rect)
                r_annot.set_colors(stroke=self.COLOR_KEYNOTE_VALID)
                r_annot.set_border(width=1.2)
                r_annot.set_info(title="MarkedUp AI Audit", subject="Keynote Legend", content=f"Keynotes {','.join(codes)} reconciled.")
                r_annot.update()

                # Stamp Used[...] badge right above the top border of the legend table
                badge_rect = self._sanitize_rect(page, leg_rect.x0 + 10, leg_rect.y0 - b_height - 2.0, leg_rect.x0 + 10 + b_width, leg_rect.y0 - 2.0, min_w=40.0, min_h=10.0)
                if badge_rect:
                    self._add_compact_badge(
                        page=page,
                        rect=badge_rect,
                        text=badge_text,
                        fill_color=self.COLOR_KEYNOTE_VALID,
                        subject="Legend Usage",
                        author="MarkedUp AI Audit",
                        content=f"Keynotes [{','.join(codes)}] are active and reconciled with floor plan tags."
                    )

        # Unused legend items stamped in amber
        for item in reconciliation.get("unused_legend_items", []):
            if not item.bbox or item.page_index is None or item.page_index >= total_pages:
                continue
            page = doc[item.page_index]
            b_width = 46.0
            b_height = 13.0
            x0 = max(0, item.bbox.x0 - b_width - 4.0)
            y0 = item.bbox.y0
            badge_rect = self._sanitize_rect(page, x0, y0, x0 + b_width, y0 + b_height, min_w=30.0, min_h=10.0)
            if badge_rect:
                self._add_compact_badge(
                    page=page,
                    rect=badge_rect,
                    text="Unused",
                    fill_color=self.COLOR_AMBER,
                    subject="Unused Legend Item",
                    author="MarkedUp AI Audit",
                    content=f"Keynote '{item.code}' is defined in legend but never placed on this sheet."
                )

        # C. Stamp 'Verified' badge on Sheet ID in title blocks for indexed sheets
        for sheet_num, sheet in graph_store.sheets.items():
            if sheet_num in graph_store.sheet_index:
                page_idx = sheet.page_index
                if page_idx < 0 or page_idx >= total_pages:
                    continue
                page = doc[page_idx]
                if sheet.bbox:
                    badge_w = 44.0
                    badge_h = 13.0
                    bx0 = sheet.bbox.x0
                    by0 = sheet.bbox.y0 - badge_h - 2.0
                    if by0 < 0:
                        by0 = sheet.bbox.y1 + 2.0
                    badge_rect = self._sanitize_rect(page, bx0, by0, bx0 + badge_w, by0 + badge_h, min_w=30.0, min_h=10.0)
                    if badge_rect:
                        self._add_compact_badge(
                            page=page,
                            rect=badge_rect,
                            text="Verified",
                            fill_color=self.COLOR_VERIFIED,
                            subject="Verified Sheet",
                            author="MarkedUp AI Audit",
                            content=f"Sheet '{sheet_num}' verified in Master Drawing Index."
                        )

    def _stamp_discrepancy_findings(self, doc: pymupdf.Document, report: AuditReport) -> None:
        """
        Stamp pinpoint vector alert badges for flagged discrepancies.
        """
        total_pages = len(doc)

        for finding in report.findings:
            page_idx = finding.page_index
            if page_idx < 0 or page_idx >= total_pages:
                continue
            page = doc[page_idx]

            # Determine badge text and color based on category
            if finding.category == AuditCategory.REFERENCE_MISSING:
                badge_text = "Reference Missing"
                color = self.COLOR_ERROR
            elif finding.category == AuditCategory.INCORRECT_REFERENCE_DETAIL:
                badge_text = "Incorrect Reference Detail"
                color = self.COLOR_ERROR
            elif finding.category in (AuditCategory.KEYNOTE_MISSING_FROM_LEGEND, AuditCategory.KEYNOTE_ORPHAN):
                badge_text = "Keynote Missing"
                color = self.COLOR_ERROR
            elif finding.category == AuditCategory.KEYNOTE_UNUSED:
                badge_text = "Unused Keynote"
                color = self.COLOR_AMBER
            elif finding.category == AuditCategory.SHEET_INDEX_MISMATCH:
                badge_text = "Index Mismatch"
                color = self.COLOR_ERROR if finding.severity == AuditSeverity.ERROR else self.COLOR_AMBER
            elif finding.category == AuditCategory.DOOR_SCHEDULE_SYNC:
                badge_text = "Door Sync Discrepancy"
                color = self.COLOR_ERROR if finding.severity == AuditSeverity.ERROR else self.COLOR_AMBER
            else:
                badge_text = finding.category.value.replace("_", " ").title()
                color = self.COLOR_ERROR if finding.severity == AuditSeverity.ERROR else self.COLOR_AMBER

            # 1. Thin unobtrusive redline highlight around target element (if bbox available)
            badge_rect = None
            if finding.bbox:
                pad = 3.0
                elem_rect = self._sanitize_rect(
                    page,
                    finding.bbox.x0 - pad,
                    finding.bbox.y0 - pad,
                    finding.bbox.x1 + pad,
                    finding.bbox.y1 + pad,
                    min_w=10.0,
                    min_h=10.0
                )
                if elem_rect:
                    rect_annot = page.add_rect_annot(elem_rect)
                    rect_annot.set_colors(stroke=color)
                    rect_annot.set_border(width=1.5, dashes=[2, 2] if finding.severity == AuditSeverity.WARNING else None)
                    rect_annot.set_info(
                        title="MarkedUp AI Audit",
                        subject=badge_text,
                        content=f"[{finding.severity.value}] {finding.message}\nSuggested Fix: {finding.suggested_fix}"
                    )
                    rect_annot.update()

                    # Place compact inline badge right next to the highlight
                    badge_w = min(160.0, max(80.0, len(badge_text) * 6.5))
                    badge_h = 14.0
                    bx0 = elem_rect.x1 + 3.0
                    by0 = elem_rect.y0
                    if bx0 + badge_w > page.rect.width:
                        bx0 = max(0, elem_rect.x0 - badge_w - 3.0)
                    badge_rect = self._sanitize_rect(page, bx0, by0, bx0 + badge_w, by0 + badge_h, min_w=40.0, min_h=12.0)

            if not badge_rect:
                # Fallback to upper corner
                badge_rect = self._sanitize_rect(page, page.rect.width - 220, 40, page.rect.width - 40, 56, min_w=40.0, min_h=12.0)

            # 2. Add compact inline FreeText badge
            content_text = f"[{finding.severity.value}] {finding.message}\nSuggested Fix: {finding.suggested_fix}"
            if finding.rfi_draft:
                content_text += f"\n\nAI Contractor RFI Draft:\n{finding.rfi_draft}"

            if badge_rect:
                self._add_compact_badge(
                    page=page,
                    rect=badge_rect,
                    text=badge_text,
                    fill_color=color,
                    subject=badge_text,
                    author="MarkedUp AI Audit",
                    content=content_text
                )

    def _add_compact_badge(
        self,
        page: pymupdf.Page,
        rect: pymupdf.Rect,
        text: str,
        fill_color: Tuple[float, float, float],
        subject: str,
        author: str,
        content: str
    ) -> Optional[pymupdf.Annot]:
        """
        Create a crisp inline vector FreeText pill badge with full Bluebeam Revu metadata.
        """
        sanitized = self._sanitize_rect(page, rect.x0, rect.y0, rect.x1, rect.y1, min_w=20.0, min_h=10.0)
        if not sanitized:
            return None
        annot = page.add_freetext_annot(
            sanitized,
            text,
            fontsize=7.5,
            fontname="helv",
            text_color=(1, 1, 1),
            fill_color=fill_color,
            align=pymupdf.TEXT_ALIGN_CENTER,
        )
        annot.set_border(width=0.5)
        annot.set_info(
            title=author,
            subject=subject,
            content=content
        )
        annot.update()
        return annot
