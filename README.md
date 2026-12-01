# BlueprintAudit

**Open-Source Construction Drawing QA/QC, PDF Hyperlinker & Knowledge Graph Engine**  
*(Free, open-source alternative to [MarkedUp.io](https://www.markedup.io/) — the Mark Cuban Companies-backed platform charging **\$2,500 / 90 days** or **\$9,000 / year** per office for Audit + RFI)*

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PyMuPDF](https://img.shields.io/badge/PyMuPDF-Spatial%20Vector%20AI-red)](https://pymupdf.readthedocs.io/)
[![Graph](https://img.shields.io/badge/Knowledge%20Graph-NetworkX%20%7C%20Neo4j-blue)](https://networkx.org/)

![BlueprintAudit Interactive Walkthrough](docs/demo.gif)

---

## Why BlueprintAudit?

In Architecture, Engineering, and Construction (AEC), a single missed cross-reference—such as a floor plan callout `3/A-501` pointing to a non-existent detail, an unscheduled door tag, or an orphaned keynote—causes RFIs, change orders, and costly jobsite delays.

**BlueprintAudit** gives architects, general contractors, and BIM/VDC coordinators the core [MarkedUp.io](https://www.markedup.io/) (*"Grammarly for Construction Drawings"*, backed by [Mark Cuban Companies](https://markcubancompanies.com)) workflow **100% free and open source**—saving teams the **\$2,500 every 90 days (\$9,000/year per office)** base subscription (plus **+\$2,500/90d** or **+\$9,000/yr** per add-on module) while keeping full control of your drawings locally:

- **Gemini 4 Hydrogen AI + LangGraph Agentic Reasoning (Go-To Mode)**: Connects to Google Gemini (`gemini-4-hydrogen` -> `3.8-flash` -> `3.7-flash` -> `3.1-flash-lite`) to disambiguate fuzzy callouts, interpret irregular drawing indexes, and synthesize executive pre-construction risk briefs for General Contractors.
- **Zero-Hallucination Deterministic Core**: Every sheet index check, detail callout traversal, door schedule match, keynote reconciliation, interactive PDF `/Link` injection, Bluebeam `/AP` badge, BCF 2.1 export, and AIA G716 RFI draft is anchored by a mathematical Property Knowledge Graph (NetworkX or Neo4j) — and still works as a safe fallback even before you connect an API key.

---

## Feature Matrix

| Feature | How It Works | Engine |
| :--- | :--- | :--- |
| **Executive Risk Brief & Fuzzy Callouts** | Synthesizes GC tender/rework risk briefs and parses non-standard callouts via Gemini 4 Hydrogen cascade | **Gemini 4 Hydrogen AI** |
| **Dead-End Callout Detection** | Traverses callouts (`3/A-501`) across sheets to separate `REFERENCE_MISSING` vs `INCORRECT_REFERENCE_DETAIL` | **Knowledge Graph** |
| **Sheet Index Compliance** | Verifies every sheet matches the Cover Sheet Drawing Index & revisions (with Gemini fallback for irregular tables) | **Parser + Gemini AI** |
| **Door Schedule Reconciliation** | Cross-checks floor plan door tags against tabular Door Schedules | **Knowledge Graph** |
| **Keynote & Legend Audit** | Reconciles plan keynotes (`08.10`) bidirectionally against legends (`Used` / `Unused` / `Orphan`) | **Knowledge Graph** |
| **Interactive PDF Hyperlinker** | Injects native PDF `/Link` GoTo jump links on Sheet Index rows, verified callouts, and detail back-links | **PyMuPDF Vector Engine** |
| **Bluebeam-Ready Vector Badges** | Stamps compact `/AP` badges (`Verified`, `Reference Missing`, `Incorrect Reference Detail`) compatible with Bluebeam Revu & Acrobat | **PyMuPDF `/AP` Engine** |
| **1-Click AIA Document G716 RFIs** | Generates ready-to-send RFI drafts for every discrepancy (copy or export `.md` / `.json`) | **LangGraph Tooling** |
| **BCF 2.1, CSV & JSON Export** | Exports `.bcf` XML packages for Revit/Navisworks/Procore plus CSV/JSON tables | **Open Standards** |
| **Interactive Knowledge Graph** | Drag, zoom, and inspect Sheets, Details, Callouts, Doors, and Keynotes via Vis.js (NetworkX or Neo4j) | **Vis.js + NetworkX / Neo4j** |

---

## Quickstart (3 Minutes)

### Option 1: Docker Compose (Fastest)

```bash
git clone https://github.com/musaoc/BluePrintAudit.git
cd BluePrintAudit
cp .env.example .env
docker compose up -d --build
```

Open **`http://localhost:8000`** in your browser.

---

### Option 2: Local Python Setup (Windows, macOS, Linux)

#### 1. Prerequisites
- **Python 3.10+** (tested on Python 3.12 & 3.13)
- `git`

#### 2. Clone & Create a Virtual Environment

```bash
git clone https://github.com/musaoc/BluePrintAudit.git
cd BluePrintAudit
python -m venv .venv
```

Activate the virtual environment:

- **Windows (PowerShell):**
  ```powershell
  .venv\Scripts\Activate.ps1
  ```
- **Windows (Command Prompt):**
  ```cmd
  .venv\Scripts\activate.bat
  ```
- **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  ```

#### 3. Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

#### 4. Configure Your Gemini AI Key (Recommended)

```bash
cp .env.example .env
```
Add your [Google AI Studio Gemini API key](https://aistudio.google.com/apikey) to `.env` (`GEMINI_API_KEY=...`) **or** paste it directly in the web UI via the **`Connect Gemini AI Key`** button in the top-right header (saved locally in browser `localStorage`).

> **Note:** Setting a Gemini API key enables **Gemini 4 Hydrogen** executive risk assessments, fuzzy callout resolution, and LLM-assisted index parsing. If no key is provided, the deterministic Knowledge Graph audit, PDF hyperlinking, Bluebeam badges, BCF 2.1, and AIA G716 RFI drafts still run automatically.

#### 5. Launch the Web App

```bash
python -m uvicorn src.api.server:app --reload --port 8000
```

Open **`http://localhost:8000`** in your browser.

---

## Step-by-Step Usage Guide

### 1. Connect Gemini AI & Choose a Drawing Set
1. Launch the app at `http://localhost:8000` and verify the top-right badge shows **`Gemini 4 Hydrogen Active`** (from `.env`) — or click **`Connect Gemini AI Key`** to paste your key in the browser.
2. To test immediately without your own blueprints, keep **`Synthetic CAD Set (4 Sheets w/ Injected Errors)`** selected.
3. To audit your own project drawings, drag and drop any multi-sheet vector CAD PDF (Arch D, Floor Plans, Details, Door Schedules) into the upload box (up to `50 MB` by default).
4. Choose **`NetworkX`** (fast zero-setup in-memory graph) or **`Neo4j`** (enterprise graph database), then click **`Run Drawing Audit`**.

### 2. Inspect QA/QC Findings & Export Tabular Reports
Filter issues by severity (`Errors Only`, `Warnings`) or discipline rule (`Callouts`, `Doors`, `Keynotes`, `Index`). Every finding includes the exact sheet number, page, rule ID, and an actionable fix. Export directly to **CSV** or **JSON**.

![QA/QC Findings Dashboard](docs/screenshots/01-findings-dashboard.png)

### 3. Explore the Cross-Sheet Knowledge Graph
Switch to the **Knowledge Graph** tab to drag, zoom, and inspect how Sheets (`G-001`, `A-101`, `A-501`, `A-601`), Details, Callouts, Door Tags, Door Schedules, and Keynotes connect across the package.

![Interactive Knowledge Graph](docs/screenshots/02-knowledge-graph.png)

### 4. Review Marked-Up Drawings & Download Bluebeam-Ready PDF / BCF
Preview any page in **Drawing Markup Preview** to inspect stamped vector badges (`Verified` in green, `Reference Missing` / `Incorrect Reference Detail` in red, `Unused` keynotes in amber), then click **`Download Bluebeam PDF`** for a fully hyperlinked PDF (`/Link` GoTo jump links + Bluebeam Revu Markups List metadata) or **`Export BCF 2.1`** for Revit / Navisworks / Procore.

![Drawing Markup Preview](docs/screenshots/03-drawing-preview.png)

### 5. Generate 1-Click AIA Document G716 RFIs
Open the **AIA G716 RFIs** tab to review ready-to-send contractor RFIs synthesized for every discrepancy. Copy any individual RFI to your clipboard or download the full **`.md`** or **`.json`** RFI package.

![AIA G716 RFI Drafts](docs/screenshots/04-aia-g716-rfis.png)

### 6. Review the Gemini 4 Hydrogen Executive Risk Assessment
Open **Executive Risk Assessment** (and watch the **Live Agent Reasoning & Execution Trace** dock at the bottom) for a tender-readiness brief highlighting scope ambiguity, procurement risks, and field rework exposure.

![Gemini 4 Hydrogen Executive Risk Assessment](docs/screenshots/05-executive-risk-brief.png)

---

## Optional: Neo4j Enterprise Graph Backend

By default, BlueprintAudit uses an in-memory **NetworkX** graph (zero setup). To use **Neo4j**:

1. Start Neo4j via Docker:
   ```bash
   docker compose --profile neo4j up -d
   ```
2. Select **Neo4j** in the sidebar or set `GRAPH_BACKEND=neo4j` and `NEO4J_URI` / `NEO4J_USER` / `NEO4J_PASSWORD` in `.env`.

---

## Running Tests

```bash
python -m pytest -v tests/
```

All 18+ unit and integration tests cover spatial parsing, graph rules, native PDF hyperlinking, FastAPI endpoints, BYOK headers, export formats, and LangGraph orchestration.

---

## Python & LangGraph Programmatic Usage

```python
from src.pipeline import BlueprintAuditPipeline

pipeline = BlueprintAuditPipeline(graph_backend="networkx")
report, graph_store, markedup_pdf_path = pipeline.process(
    "path/to/drawings.pdf",
    output_pdf_name="markedup_output.pdf",
)

print(f"Sheets: {report.total_sheets}, Findings: {len(report.findings)}")
print(f"Marked-up PDF saved to: {markedup_pdf_path}")
```

Or run the stateful **LangGraph** workflow (`src/agent/graph.py`):

```python
from src.agent import LangGraphAuditPipeline

agent_pipeline = LangGraphAuditPipeline(graph_backend="networkx")
report, graph_store, markedup_pdf_path = agent_pipeline.process("path/to/drawings.pdf")
```

---

## Repository Structure

```text
BluePrintAudit/
├── .github/workflows/ci.yml        # Automated pytest + Docker CI
├── docs/
│   ├── demo.gif                    # Animated walkthrough shown above
│   └── screenshots/                # UI screenshots used in documentation
├── src/
│   ├── agent/                      # LangGraph StateGraph, registry, and AIA G716 RFI tools
│   ├── api/                        # FastAPI server, upload/TTL security, REST & export endpoints
│   ├── audit/                      # Deterministic ConTech QA/QC rules and orchestrator
│   ├── generator/                  # Synthetic multi-sheet CAD PDF generator
│   ├── graph/                      # Dual Graph Store (NetworkX & Neo4j)
│   ├── llm/                        # BYOK Gemini Hydrogen / Flash cascade client
│   ├── markup/                     # PDF /Link hyperlinker, Bluebeam /AP annotator, BCF 2.1 exporter
│   ├── models/                     # Pydantic v2 domain schemas
│   ├── parser/                     # PyMuPDF spatial vector & pdfplumber table parsers
│   ├── ui/                         # Optional legacy Streamlit dashboard
│   └── web/                        # Persistent HTML5/CSS/Vis.js Single-Page App
├── tests/                          # Pytest unit & integration suite
├── .env.example                    # Environment configuration template
├── Dockerfile                      # Container image
├── docker-compose.yml              # App + optional Neo4j compose stack
├── architecture.md                 # Detailed technical architecture specification
├── CONTRIBUTING.md                 # Contributor & new-rule guide
├── LICENSE                         # MIT License
└── requirements.txt                # Python dependencies
```

---

## Troubleshooting

- **`ModuleNotFoundError` when running `pytest` or `uvicorn`:** Make sure your virtual environment (`.venv`) is activated and `pip install -r requirements.txt` succeeded.
- **`413 File Too Large` on upload:** Increase `MAX_UPLOAD_MB` in `.env` (default `50`) and `client_max_body_size` in Nginx if behind a reverse proxy.
- **Scanned / Raster PDFs:** BlueprintAudit parses vector CAD text directly via PyMuPDF and `pdfplumber`. If a PDF is a flat raster scan without embedded text, run OCR (e.g., Bluebeam OCR or `ocrmypdf`) first before uploading.

---

## Documentation & License

- [Architecture Specification](architecture.md)
- [Contributing Guide](CONTRIBUTING.md)
- Licensed under the [MIT License](LICENSE).
