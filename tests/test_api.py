"""
Unit tests for FastAPI endpoints and asynchronous audit lifecycle.
"""

import time
import pytest
from fastapi.testclient import TestClient
from src.api.server import app

client = TestClient(app)


def test_health_and_config_endpoints():
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    cfg = client.get("/api/config")
    assert cfg.status_code == 200
    data = cfg.json()
    assert "max_upload_mb" in data
    assert "server_llm_enabled" in data
    assert isinstance(data["models"], list)


def test_eval_docs_endpoint():
    response = client.get("/api/eval-docs")
    assert response.status_code == 200
    data = response.json()
    assert "files" in data
    assert isinstance(data["files"], list)


def test_generate_synthetic_endpoint():
    response = client.post("/api/generate-synthetic")
    assert response.status_code == 200
    data = response.json()
    assert "pdf_path" in data
    assert data["filename"] == "sample_cad_set.pdf"


def test_audit_lifecycle_endpoints():
    # 1. Generate drawing set
    gen_res = client.post("/api/generate-synthetic")
    pdf_path = gen_res.json()["pdf_path"]

    # 2. Trigger audit job
    audit_res = client.post("/api/audit", json={
        "pdf_path": pdf_path,
        "graph_backend": "networkx"
    })
    assert audit_res.status_code == 200
    job_id = audit_res.json()["job_id"]
    assert job_id.startswith("job-")

    # 3. Poll until completed (timeout 15s)
    max_wait = 15
    start = time.time()
    completed = False

    while time.time() - start < max_wait:
        status_res = client.get(f"/api/status/{job_id}")
        assert status_res.status_code == 200
        data = status_res.json()
        if data["status"] == "completed":
            completed = True
            break
        elif data["status"] == "failed":
            pytest.fail(f"Audit job failed: {data.get('error')}")
        time.sleep(0.5)

    assert completed is True
    assert data["report"]["summary"]["errors"] > 0

    # 4. Fetch graph data
    graph_res = client.get(f"/api/graph/{job_id}")
    assert graph_res.status_code == 200
    graph_data = graph_res.json()
    assert "nodes" in graph_data
    assert "edges" in graph_data
    assert len(graph_data["nodes"]) > 0

    # 5. Download marked up PDF
    dl_res = client.get(f"/api/download/{job_id}")
    assert dl_res.status_code == 200
    assert dl_res.headers["content-type"] == "application/pdf"

    # 6. Fetch live logs endpoint
    log_res = client.get(f"/api/logs/{job_id}")
    assert log_res.status_code == 200
    logs = log_res.json()["logs"]
    assert isinstance(logs, list)
    assert len(logs) > 0
    assert any("Document AI" in l or "Extracted" in l or "Audit" in l for l in logs)

    # 7. Download BCF 2.1 XML package
    bcf_res = client.get(f"/api/bcf/{job_id}")
    assert bcf_res.status_code == 200
    assert bcf_res.headers["content-type"] == "application/zip"
    assert len(bcf_res.content) > 100

    # 8. Fetch AIA Document G716 RFIs
    rfi_res = client.get(f"/api/rfis/{job_id}")
    assert rfi_res.status_code == 200
    rfi_data = rfi_res.json()
    assert rfi_data["total"] > 0
    assert rfi_data["rfis"][0]["rfi_number"] == "RFI-001"
    assert rfi_data["rfis"][0]["status"] == "DRAFTED_AIA_G716"

    # 9. Export JSON and CSV reports
    json_res = client.get(f"/api/export/{job_id}/json")
    assert json_res.status_code == 200
    assert "application/json" in json_res.headers["content-type"]

    csv_res = client.get(f"/api/export/{job_id}/csv")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "Severity,Category,Sheet" in csv_res.text

    # 10. Ensure sheet_labels are populated and BYOK key never leaks into logs/status
    status_after = client.get(f"/api/status/{job_id}").json()
    assert len(status_after.get("sheet_labels", [])) == 4
    fake_secret = "dummy-test-gemini-key-do-not-leak"
    client.get(f"/api/executive-summary/{job_id}", headers={"X-Gemini-Api-Key": fake_secret})
    logs_after = client.get(f"/api/logs/{job_id}").json()["logs"]
    assert all(fake_secret not in line for line in logs_after)


def test_upload_and_path_traversal_security():
    # Reject arbitrary local filesystem path
    bad_audit = client.post("/api/audit", json={
        "pdf_path": "C:/Windows/System32/drivers/etc/hosts",
        "graph_backend": "networkx"
    })
    assert bad_audit.status_code == 403

    # Reject non-PDF extension
    bad_ext = client.post("/api/upload", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert bad_ext.status_code == 400

    # Reject invalid PDF magic header
    bad_magic = client.post("/api/upload", files={"file": ("fake.pdf", b"not a pdf", "application/pdf")})
    assert bad_magic.status_code == 400


def test_upload_endpoint():
    dummy_pdf_content = b"%PDF-1.4 dummy pdf content %%EOF"
    files = {"file": ("test_upload.pdf", dummy_pdf_content, "application/pdf")}
    res = client.post("/api/upload", files=files)
    assert res.status_code == 200
    data = res.json()
    assert data["filename"] == "test_upload.pdf"
    assert "saved_path" in data

