"""
FastAPI Server for BlueprintAudit.
Provides asynchronous background audit job management, REST endpoints,
BYOK LLM support, AIA G716 RFI drafting, and static web app hosting.
"""

import csv
import io
import re
import time
import uuid
import threading
from pathlib import Path
from typing import Dict, Any, Optional, List
import pymupdf
from fastapi import FastAPI, UploadFile, File, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src.pipeline import BlueprintAuditPipeline
from src.generator import SyntheticDrawingGenerator
from src.agent.tools import AuditAgentTools
from src.llm import GeminiClient
from src.models import AuditReport
from src.markup import BcfExporter
from src.config import (
    OUTPUT_DIR,
    BASE_DIR,
    MAX_UPLOAD_MB,
    JOB_TTL_SECONDS,
    ALLOW_SERVER_GEMINI_KEY,
    GEMINI_API_KEY,
    GEMINI_MODELS,
)

app = FastAPI(
    title="BlueprintAudit API",
    description="Open-Source Construction Drawing QA/QC & Knowledge Graph Audit Engine API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory job state store
jobs: Dict[str, Dict[str, Any]] = {}
active_pipelines: Dict[str, BlueprintAuditPipeline] = {}
jobs_lock = threading.Lock()

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
WEB_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR = OUTPUT_DIR / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
EXAMPLES_DIR = BASE_DIR / "examples"
EVAL_DIR = BASE_DIR / "Eval_Docs"

MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024


class AuditRequest(BaseModel):
    pdf_path: str
    graph_backend: str = "networkx"


def _sanitize_filename(filename: str) -> str:
    """Strip directory traversal components and unsafe characters from uploaded filenames."""
    base = Path(filename or "drawing.pdf").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    if not cleaned:
        cleaned = "drawing.pdf"
    if not cleaned.lower().endswith(".pdf"):
        cleaned += ".pdf"
    return cleaned


def _is_within_dir(target: Path, parent: Path) -> bool:
    """Return True if resolved target sits inside resolved parent directory."""
    try:
        target.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _resolve_allowed_pdf_path(raw_path: str) -> Path:
    """
    Prevent arbitrary local file reads on public deployments.
    Only permits files inside uploads/, examples/, Eval_Docs/ (if present),
    or the generated sample_cad_set.pdf in output/.
    """
    if not raw_path or not isinstance(raw_path, str):
        raise HTTPException(status_code=400, detail="Missing pdf_path.")

    candidate = Path(raw_path)
    try:
        resolved = candidate.resolve()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid pdf_path.")

    allowed_roots = [UPLOADS_DIR, EXAMPLES_DIR, EVAL_DIR]
    synthetic_path = (OUTPUT_DIR / "sample_cad_set.pdf").resolve()

    is_allowed = (resolved == synthetic_path) or any(
        root.exists() and _is_within_dir(resolved, root) for root in allowed_roots
    )
    if not is_allowed:
        raise HTTPException(
            status_code=403,
            detail="Access denied: pdf_path must reference an uploaded or sample drawing.",
        )

    if not resolved.exists() or not resolved.is_file():
        raise HTTPException(status_code=404, detail=f"File not found: {candidate.name}")

    return resolved


def cleanup_expired_jobs() -> None:
    """Remove expired jobs and temporary artifacts older than JOB_TTL_SECONDS."""
    if JOB_TTL_SECONDS <= 0:
        return
    now = time.time()
    expired_ids: List[str] = []

    with jobs_lock:
        for jid, info in list(jobs.items()):
            created = info.get("created_at", now)
            if now - created > JOB_TTL_SECONDS:
                expired_ids.append(jid)

        for jid in expired_ids:
            info = jobs.pop(jid, {})
            active_pipelines.pop(jid, None)

            markedup = info.get("markedup_pdf")
            if markedup and Path(markedup).exists():
                try:
                    Path(markedup).unlink()
                except OSError:
                    pass

            for preview in OUTPUT_DIR.glob(f"preview_{jid}_p*.png"):
                try:
                    preview.unlink()
                except OSError:
                    pass

            bcf_file = OUTPUT_DIR / f"BlueprintAudit_BCF_{jid}.bcf"
            if bcf_file.exists():
                try:
                    bcf_file.unlink()
                except OSError:
                    pass

    # Also prune stale files in uploads directory
    if UPLOADS_DIR.exists():
        for up in UPLOADS_DIR.iterdir():
            if up.is_file():
                try:
                    if now - up.stat().st_mtime > JOB_TTL_SECONDS:
                        up.unlink()
                except OSError:
                    pass


def run_audit_worker(
    job_id: str,
    pdf_path: str,
    graph_backend: str,
    gemini_api_key: Optional[str] = None,
):
    """
    Background worker thread executing the complete drawing audit.
    Updates progress safely without blocking the event loop and records live execution logs.
    Note: User BYOK API keys are kept strictly in local function scope and never stored in job state.
    """
    try:
        def log_cb(msg: str):
            with jobs_lock:
                if job_id in jobs:
                    jobs[job_id].setdefault("logs", []).append(msg)

        jobs[job_id]["status"] = "running"
        jobs[job_id]["progress"] = 15
        jobs[job_id]["step"] = "Extracting spatial CAD entities (title blocks, callouts, tags)..."
        log_cb(f"Initializing audit on: {Path(pdf_path).name}")

        pipeline = BlueprintAuditPipeline(
            graph_backend=graph_backend,
            gemini_api_key=gemini_api_key,
        )
        pipeline.add_log_callback(log_cb)
        active_pipelines[job_id] = pipeline

        jobs[job_id]["progress"] = 40
        jobs[job_id]["step"] = "Parsing tabular schedules and master sheet index..."

        output_pdf_name = f"markedup_{job_id}.pdf"
        report, graph_store, markedup_path = pipeline.process(
            pdf_path, output_pdf_name=output_pdf_name
        )

        jobs[job_id]["progress"] = 75
        jobs[job_id]["step"] = "Executing ConTech QA/QC audit rules against Knowledge Graph..."

        graph_data = graph_store.export_graph_data()

        # Build dynamic sheet labels for the Drawing Preview page selector
        sheet_labels = [
            {
                "page": s.page_index + 1,
                "sheet_number": s.sheet_number,
                "title": s.title or f"Sheet {s.sheet_number}",
            }
            for s in sorted(graph_store.sheets.values(), key=lambda x: x.page_index)
        ]

        jobs[job_id]["progress"] = 90
        jobs[job_id]["step"] = "Injecting Bluebeam-compatible PDF annotations and appearance streams..."

        doc = pymupdf.open(str(markedup_path))
        jobs[job_id]["page_count"] = len(doc)
        init_page = 1 if len(doc) >= 2 else 0
        init_img_path = OUTPUT_DIR / f"preview_{job_id}_p{init_page + 1}.png"
        if not init_img_path.exists():
            pix = doc[init_page].get_pixmap(dpi=130)
            pix.save(str(init_img_path))
        doc.close()

        jobs[job_id]["status"] = "completed"
        jobs[job_id]["progress"] = 100
        jobs[job_id]["step"] = "Audit successfully finished!"
        jobs[job_id]["report"] = report.model_dump()
        jobs[job_id]["markedup_pdf"] = str(markedup_path)
        jobs[job_id]["graph_data"] = graph_data
        jobs[job_id]["sheet_labels"] = sheet_labels
        jobs[job_id]["preview_images"] = [str(init_img_path)]

    except Exception as e:
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["error"] = str(e)
        jobs[job_id]["step"] = f"Error occurred: {str(e)}"


@app.get("/health")
def health_check():
    """Container and reverse-proxy health endpoint."""
    return {"status": "ok", "version": "1.0.0"}


@app.get("/api/config")
def get_public_config():
    """Return non-sensitive runtime configuration for the web UI."""
    return {
        "max_upload_mb": MAX_UPLOAD_MB,
        "job_ttl_seconds": JOB_TTL_SECONDS,
        "server_llm_enabled": bool(ALLOW_SERVER_GEMINI_KEY and GEMINI_API_KEY),
        "models": GEMINI_MODELS,
    }


@app.post("/api/upload")
async def upload_drawing(file: UploadFile = File(...)):
    """Upload a custom construction drawing PDF with size and magic-byte validation."""
    cleanup_expired_jobs()

    raw_name = file.filename or ""
    if not raw_name.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    chunks: List[bytes] = []
    total_size = 0
    chunk_size = 1024 * 1024  # 1 MB

    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"File exceeds maximum allowed upload size of {MAX_UPLOAD_MB} MB.",
            )
        chunks.append(chunk)

    content = b"".join(chunks)
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Invalid file content: missing PDF header.")

    safe_name = _sanitize_filename(raw_name)
    file_id = uuid.uuid4().hex[:8]
    save_path = UPLOADS_DIR / f"{file_id}_{safe_name}"
    with open(save_path, "wb") as f:
        f.write(content)

    return {
        "filename": safe_name,
        "saved_path": str(save_path),
        "size_bytes": len(content),
    }


@app.post("/api/generate-synthetic")
def generate_synthetic():
    """Generate a realistic 4-sheet CAD drawing set with injected errors."""
    cleanup_expired_jobs()
    gen_path = OUTPUT_DIR / "sample_cad_set.pdf"
    generator = SyntheticDrawingGenerator(str(gen_path))
    generated_file = generator.generate()
    return {
        "message": "Synthetic CAD drawing set created successfully.",
        "pdf_path": str(generated_file),
        "filename": "sample_cad_set.pdf",
    }


@app.get("/api/eval-docs")
def list_eval_docs():
    """List available sample drawings in examples/, Eval_Docs/ (if present), and output/."""
    files = []

    for folder, source_label in [(EXAMPLES_DIR, "Examples"), (EVAL_DIR, "Eval_Docs")]:
        if folder.exists():
            for p in sorted(folder.glob("*.pdf")):
                files.append({
                    "name": p.name,
                    "path": str(p),
                    "source": source_label,
                    "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
                })

    synth_path = OUTPUT_DIR / "sample_cad_set.pdf"
    if synth_path.exists():
        files.append({
            "name": "sample_cad_set.pdf (Injected QA/QC Errors)",
            "path": str(synth_path),
            "source": "Synthetic Generator",
            "size_mb": round(synth_path.stat().st_size / (1024 * 1024), 2),
        })

    return {"files": files}


@app.post("/api/audit")
def start_audit(
    req: AuditRequest,
    x_gemini_api_key: Optional[str] = Header(default=None, alias="X-Gemini-Api-Key"),
):
    """Start an asynchronous audit job in a background worker."""
    cleanup_expired_jobs()
    resolved_pdf = _resolve_allowed_pdf_path(req.pdf_path)

    if req.graph_backend not in ("networkx", "neo4j"):
        raise HTTPException(status_code=400, detail="graph_backend must be 'networkx' or 'neo4j'.")

    job_id = f"job-{uuid.uuid4().hex[:8]}"
    with jobs_lock:
        jobs[job_id] = {
            "job_id": job_id,
            "pdf_path": str(resolved_pdf),
            "filename": resolved_pdf.name,
            "graph_backend": req.graph_backend,
            "status": "queued",
            "progress": 0,
            "step": "Initializing audit worker...",
            "report": None,
            "markedup_pdf": None,
            "graph_data": None,
            "sheet_labels": [],
            "error": None,
            "logs": [],
            "created_at": time.time(),
        }

    thread = threading.Thread(
        target=run_audit_worker,
        args=(job_id, str(resolved_pdf), req.graph_backend, x_gemini_api_key),
        daemon=True,
    )
    thread.start()

    return {"job_id": job_id, "status": "queued"}


@app.get("/api/status/{job_id}")
def get_job_status(job_id: str):
    """Poll job status and progress."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job ID not found.")
    return jobs[job_id]


@app.get("/api/logs/{job_id}")
def get_job_logs(job_id: str):
    """Return live execution log trace for the specified job."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job ID not found.")
    return {"logs": jobs[job_id].get("logs", [])}


@app.get("/api/graph/{job_id}")
def get_job_graph(job_id: str):
    """Return nodes and edges for Vis.js visualization."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job ID not found.")
    job = jobs[job_id]
    if job.get("status") != "completed":
        raise HTTPException(status_code=400, detail="Audit not yet completed.")
    return job.get("graph_data", {"nodes": [], "edges": []})


@app.get("/api/preview/{job_id}/{page_num}")
def get_page_preview(job_id: str, page_num: int):
    """Return rendered PNG image of drawing page, rendering on-demand if needed."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job ID not found.")
    if page_num < 1:
        raise HTTPException(status_code=400, detail="Page number must be >= 1.")

    img_path = OUTPUT_DIR / f"preview_{job_id}_p{page_num}.png"
    if not img_path.exists():
        job = jobs[job_id]
        markedup_path = job.get("markedup_pdf")
        if not markedup_path or not Path(markedup_path).exists():
            raise HTTPException(status_code=404, detail="Marked-up PDF not available.")
        try:
            doc = pymupdf.open(markedup_path)
            idx = page_num - 1
            if 0 <= idx < len(doc):
                pix = doc[idx].get_pixmap(dpi=130)
                pix.save(str(img_path))
                doc.close()
            else:
                doc.close()
                raise HTTPException(status_code=404, detail=f"Page {page_num} out of range.")
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to render preview: {e}")

    return FileResponse(str(img_path), media_type="image/png")


@app.get("/api/download/{job_id}")
def download_markedup_pdf(job_id: str):
    """Download the Bluebeam-ready annotated PDF."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job ID not found.")
    job = jobs[job_id]
    markedup_path = job.get("markedup_pdf")
    if not markedup_path or not Path(markedup_path).exists():
        raise HTTPException(status_code=400, detail="Marked-up PDF not found or not yet generated.")

    return FileResponse(
        path=markedup_path,
        media_type="application/pdf",
        filename=f"BlueprintAudit_MarkedUp_{job.get('filename', 'drawing')}.pdf",
    )


@app.get("/api/bcf/{job_id}")
def download_bcf_package(job_id: str):
    """Download the BCF 2.1 XML package (.bcf) for BIM / Revit / Navisworks / Procore import."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job ID not found.")
    job = jobs[job_id]
    if job.get("status") != "completed" or not job.get("report"):
        raise HTTPException(status_code=400, detail="Audit not yet completed.")

    report = AuditReport(**job["report"])
    bcf_path = OUTPUT_DIR / f"BlueprintAudit_BCF_{job_id}.bcf"
    exporter = BcfExporter(report)
    exporter.export(str(bcf_path))

    return FileResponse(
        path=str(bcf_path),
        media_type="application/zip",
        filename=f"BlueprintAudit_BCF_{job.get('filename', 'drawing')}.bcf",
    )


@app.get("/api/rfis/{job_id}")
def get_job_rfis(job_id: str):
    """Generate structured AIA Document G716 RFIs from detected audit discrepancies."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job ID not found.")
    job = jobs[job_id]
    if job.get("status") != "completed" or not job.get("report"):
        raise HTTPException(status_code=400, detail="Audit not yet completed.")

    report = AuditReport(**job["report"])
    # Prioritize ERROR severity first, then WARNING/INFO
    severity_rank = {"ERROR": 0, "WARNING": 1, "INFO": 2}
    sorted_findings = sorted(
        report.findings,
        key=lambda f: severity_rank.get(f.severity.value, 9),
    )

    rfis = [
        AuditAgentTools.draft_aia_g716_rfi(
            discrepancy=f.model_dump(mode="json"),
            project_name=report.project_name,
            rfi_index=idx,
        )
        for idx, f in enumerate(sorted_findings, start=1)
    ]

    return {
        "project_name": report.project_name,
        "total": len(rfis),
        "rfis": rfis,
    }


@app.get("/api/export/{job_id}/json")
def export_report_json(job_id: str):
    """Download structured JSON audit report."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job ID not found.")
    job = jobs[job_id]
    if job.get("status") != "completed" or not job.get("report"):
        raise HTTPException(status_code=400, detail="Audit not yet completed.")

    import json
    payload = json.dumps(job["report"], indent=2)
    filename = f"BlueprintAudit_Report_{Path(job.get('filename', 'drawing')).stem}.json"
    return Response(
        content=payload,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/export/{job_id}/csv")
def export_report_csv(job_id: str):
    """Download tabular CSV audit findings for Excel / Procore / Bluebeam import."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job ID not found.")
    job = jobs[job_id]
    if job.get("status") != "completed" or not job.get("report"):
        raise HTTPException(status_code=400, detail="Audit not yet completed.")

    report = AuditReport(**job["report"])
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["ID", "Severity", "Category", "Sheet", "Page", "Message", "Suggested Fix"])
    for f in report.findings:
        writer.writerow([
            f.id,
            f.severity.value,
            f.category.value,
            f.sheet_number,
            f.page_index + 1,
            f.message,
            f.suggested_fix,
        ])

    filename = f"BlueprintAudit_Findings_{Path(job.get('filename', 'drawing')).stem}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/executive-summary/{job_id}")
def get_executive_summary(
    job_id: str,
    x_gemini_api_key: Optional[str] = Header(default=None, alias="X-Gemini-Api-Key"),
):
    """Generate executive risk brief via Gemini Flash cascade (or deterministic fallback)."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job ID not found.")
    job = jobs[job_id]
    if job.get("status") != "completed":
        raise HTTPException(status_code=400, detail="Audit not yet completed.")

    pipeline = active_pipelines.get(job_id)
    if not pipeline:
        pipeline = BlueprintAuditPipeline(
            graph_backend=job.get("graph_backend", "networkx"),
            gemini_api_key=x_gemini_api_key,
        )
        active_pipelines[job_id] = pipeline

    def log_cb(msg: str):
        with jobs_lock:
            if job_id in jobs:
                jobs[job_id].setdefault("logs", []).append(msg)

    # Apply per-request BYOK key if supplied
    if x_gemini_api_key and x_gemini_api_key.strip():
        byok_client = GeminiClient(api_key=x_gemini_api_key.strip())
        byok_client.add_log_callback(log_cb)
        pipeline.audit_engine.llm = byok_client

    pipeline.add_log_callback(log_cb)

    report = AuditReport(**job["report"])
    summary_text = pipeline.audit_engine.generate_executive_summary(report)
    ai_powered = bool(pipeline.audit_engine.llm and pipeline.audit_engine.llm.is_available)
    return {"executive_summary": summary_text, "ai_powered": ai_powered}


# Mount local lib static assets (Vis.js, etc.)
LIB_DIR = BASE_DIR / "lib"
if LIB_DIR.exists():
    app.mount("/lib", StaticFiles(directory=str(LIB_DIR)), name="lib")

# Mount static files at root
app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="static")
