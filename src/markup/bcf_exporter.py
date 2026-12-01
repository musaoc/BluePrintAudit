"""
BCF (BIM Collaboration Format) Exporter for BlueprintAudit AI.
Converts 2D CAD QA/QC audit findings into standard BCF 2.1 packages (.bcf / .zip)
compatible with Autodesk Revit, Navisworks, Solibri, Procore, and BIM Track.
"""

import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from xml.etree import ElementTree as ET

from src.models import AuditReport, AuditFinding


class BcfExporter:
    """
    Exports AuditReport findings as an open-standard BCF 2.1 package (.bcfzip / .bcf).
    """

    def __init__(self, report: AuditReport):
        self.report = report

    def export(self, output_path: str) -> str:
        """
        Bundle all findings into a compliant BCF 2.1 zip container.
        """
        out_file = Path(output_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        with zipfile.ZipFile(out_file, "w", zipfile.ZIP_DEFLATED) as zf:
            # 1. Root version file
            version_xml = '<?xml version="1.0" encoding="UTF-8"?>\n<Version VersionId="2.1"/>'
            zf.writestr("bcf.version", version_xml)

            # 2. Add topic folder for each audit finding
            for idx, finding in enumerate(self.report.findings, start=1):
                topic_guid = str(uuid.uuid4())
                folder_name = topic_guid

                # markup.bcf
                markup_xml = self._build_markup_xml(finding, idx, topic_guid, now_iso)
                zf.writestr(f"{folder_name}/markup.bcf", markup_xml)

                # viewpoint.bcfv
                viewpoint_xml = self._build_viewpoint_xml(finding)
                zf.writestr(f"{folder_name}/viewpoint.bcfv", viewpoint_xml)

        return str(out_file)

    def _build_markup_xml(self, finding: AuditFinding, index: int, topic_guid: str, date_iso: str) -> str:
        root = ET.Element(
            "Markup",
            {
                "xmlns": "http://www.buildingsmart-tech.org/specifications/bcf-v2.1",
                "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
            }
        )

        header = ET.SubElement(root, "Header")
        ET.SubElement(
            header,
            "File",
            {
                "IfcProject": self.report.project_name or "CAD Drawing QA/QC",
                "Date": date_iso
            }
        )

        topic = ET.SubElement(
            root,
            "Topic",
            {
                "Guid": topic_guid,
                "TopicType": "Issue",
                "TopicStatus": "Open"
            }
        )

        title_elem = ET.SubElement(topic, "Title")
        title_elem.text = f"[{finding.sheet_number}] {finding.category}: {finding.message[:70]}"

        priority_elem = ET.SubElement(topic, "Priority")
        priority_elem.text = finding.severity.value

        index_elem = ET.SubElement(topic, "Index")
        index_elem.text = str(index)

        creation_date = ET.SubElement(topic, "CreationDate")
        creation_date.text = date_iso

        author = ET.SubElement(topic, "CreationAuthor")
        author.text = "BlueprintAudit AI"

        desc = ET.SubElement(topic, "Description")
        desc.text = f"{finding.message}\n\nRecommended Action: {finding.suggested_fix}"

        # Document / Sheet reference
        doc_ref = ET.SubElement(topic, "DocumentReference", {"Guid": str(uuid.uuid4())})
        doc_name = ET.SubElement(doc_ref, "ReferencedDocument")
        doc_name.text = finding.sheet_number or "General Drawing"
        doc_desc = ET.SubElement(doc_ref, "Description")
        doc_desc.text = f"Drawing Sheet: {finding.sheet_number} (Page {finding.page_index + 1})"

        return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="utf-8").decode("utf-8")

    def _build_viewpoint_xml(self, finding: AuditFinding) -> str:
        root = ET.Element(
            "VisualizationInfo",
            {
                "xmlns": "http://www.buildingsmart-tech.org/specifications/bcf-v2.1",
                "Guid": str(uuid.uuid4())
            }
        )

        # 2D Orthogonal camera mapping to the finding's bounding box
        ortho = ET.SubElement(root, "OrthogonalCamera")
        cam_view = ET.SubElement(ortho, "CameraViewPoint")
        x_val = str(finding.bbox.x0 if finding.bbox else 0.0)
        y_val = str(finding.bbox.y0 if finding.bbox else 0.0)
        ET.SubElement(cam_view, "X").text = x_val
        ET.SubElement(cam_view, "Y").text = y_val
        ET.SubElement(cam_view, "Z").text = "0.0"

        cam_dir = ET.SubElement(ortho, "CameraDirection")
        ET.SubElement(cam_dir, "X").text = "0.0"
        ET.SubElement(cam_dir, "Y").text = "0.0"
        ET.SubElement(cam_dir, "Z").text = "-1.0"

        cam_up = ET.SubElement(ortho, "CameraUpVector")
        ET.SubElement(cam_up, "X").text = "0.0"
        ET.SubElement(cam_up, "Y").text = "1.0"
        ET.SubElement(cam_up, "Z").text = "0.0"

        ET.SubElement(ortho, "ViewToWorldScale").text = "1.0"

        return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="utf-8").decode("utf-8")
