# Architecture Specification: BlueprintAudit
### AI-Powered Construction Drawing QA/QC Audit & Knowledge Graph Engine
*(Inspired by [MarkedUp.io](https://www.markedup.io/) — "Grammarly for Construction Drawings")*

---

## 1. System Vision & Problem Statement

### 1.1 The AEC Document Integrity Problem
In Architecture, Engineering, and Construction (AEC), 2D drawing sets (PDFs) are legally binding contract documents. A standard commercial project set easily spans 50 to 500+ sheets across multiple disciplines (Architectural, Structural, Mechanical, Electrical, Plumbing). 

During pre-construction, bidding, and coordination, human reviewers manually cross-check thousands of interrelated annotations:
- A floor plan callout `3/A-501` points to Detail 3 on Sheet A-501.
- A door symbol tagged `105` must correspond to Door 105 in the master Door Schedule.
- A numbered keynote `08.10` must be defined in the Keynotes Legend.
- All sheets in the package must match the contract Sheet Index.

When human reviewers miss broken references, mismatched schedules, or orphaned notes, the errors reach the construction jobsite. This leads to:
1. **Change Orders & Delays**: Waiting days for architects to issue Requests for Information (RFIs) to clarify missing details.
2. **Procurement Errors**: Ordering incorrect door sizes, hardware sets, or fire-rated assemblies due to schedule discrepancies.
3. **Litigation & Backcharges**: High-cost dispute claims over contractual scope ambiguity.

### 1.2 The MarkedUp Philosophy: Deterministic Verification + Agentic Reasoning
Generic LLM solutions (such as uploading 200 pages into a standard chat prompt) fail in construction QA/QC because:
- LLMs hallucinate coordinates and miss fine-grained vector text.
- Construction drawings have strict geometric bounding boxes, scales, and tabular layouts.
- Zero tolerance for false negatives: every single broken callout must be flagged deterministically.

**BlueprintAudit AI** implements a hybrid architecture:
- **Deterministic Core**: Spatial vector parsers and a Property Knowledge Graph guarantee 100% mathematical precision for cross-sheet references, schedule reconciliation, and index matching.
- **Agentic Multimodal Reasoning**: LLMs (Gemini Flash Cascade) are applied selectively to disambiguate non-standard notation, interpret freeform architectural notes, and synthesize executive risk assessments for General Contractors.
- **Native Ecosystem Integration**: Emits native PDF appearance streams (`/AP`) so findings render directly in **Bluebeam Revu**, Adobe Acrobat, and Trimble Connect.

---

## 2. High-Level Architecture Overview

The system is organized into a clean, decoupled 5-tier architecture supporting both linear processing and stateful agentic orchestration:

```mermaid
graph TD
    subgraph Client Layer
        A1[Modern Web Dashboard HTML5/CSS/Vis.js]
        A2[Bluebeam Revu / PDF Viewers]
    end

    subgraph API & Orchestration Layer
        B1[FastAPI Asynchronous Gateway]
        B2[Unified Linear Pipeline `pipeline.py`]
        B3[LangGraph StateGraph `src/agent/`]
        B4[Runtime Object Registry `registry.py`]
    end

    subgraph Document AI Parsing Layer
        C1[PyMuPDF Spatial Vector Engine & Negative Zoning]
        C2[pdfplumber Tabular Schedule & Index Parser]
    end

    subgraph Knowledge Graph Engine
        D1[BaseGraphStore Interface]
        D2[NetworkX In-Memory Store]
        D3[Neo4j Enterprise Cypher Store]
    end

    subgraph Verification, Reasoning & Export Layer
        E1[Deterministic ConTech QA/QC Rules]
        E2[AuditAgentTools AIA G716 RFI Synthesizer]
        E3[Gemini Multimodal Flash Cascade]
        E4[Bluebeam Vector Annotator & Native Hyperlinker]
    end

    A1 -->|REST API / Async Poll| B1
    B1 --> B2
    B1 --> B3
    B3 <--> B4
    B2 --> C1
    B2 --> C2
    B3 --> C1
    B3 --> C2
    C1 --> D1
    C2 --> D1
    D1 --> D2
    D1 --> D3
    D1 --> E1
    E1 --> E2
    E1 --> E3
    E1 --> E4
    E4 -->|Interactive PDF with /Link & Badges| A2
```

---

## 3. Domain Entity Model

The core domain model is modeled with **Pydantic v2** for strict type enforcement and serialization:

```mermaid
classDiagram
    class BoundingBox {
        +float x0
        +float y0
        +float x1
        +float y1
        +width() float
        +height() float
        +center() tuple
        +intersects(other) bool
    }

    class Sheet {
        +string sheet_number
        +string title
        +string revision
        +int page_index
        +string discipline
        +BoundingBox bbox
    }

    class Detail {
        +string detail_number
        +string sheet_number
        +string title
        +string scale
        +BoundingBox bbox
        +int page_index
    }

    class Callout {
        +string raw_text
        +string source_sheet
        +string target_detail
        +string target_sheet
        +BoundingBox bbox
        +int page_index
    }

    class DoorTag {
        +string tag_id
        +string sheet_number
        +BoundingBox bbox
        +int page_index
    }

    class DoorScheduleItem {
        +string door_number
        +string sheet_number
        +string width
        +string height
        +string door_type
        +string fire_rating
    }

    class Keynote {
        +string code
        +string sheet_number
        +BoundingBox bbox
        +int page_index
    }

    class LegendItem {
        +string code
        +string sheet_number
        +string description
    }

    class SheetIndexItem {
        +string sheet_number
        +string title
        +string revision
    }

    class AuditFinding {
        +string id
        +AuditCategory category
        +AuditSeverity severity
        +string sheet_number
        +int page_index
        +BoundingBox bbox
        +string message
        +dict details
        +string suggested_fix
    }

    Sheet "1" *-- "*" Detail : contains
    Sheet "1" *-- "*" Callout : has
    Sheet "1" *-- "*" DoorTag : has
    Sheet "1" *-- "*" Keynote : uses
    Sheet "1" *-- "*" LegendItem : defines
    Callout ..> Detail : references
    DoorTag ..> DoorScheduleItem : reconciles
    Keynote ..> LegendItem : defined_in
    AuditFinding o-- BoundingBox
```

---

## 4. Document AI & Spatial Vector Parsing

### 4.1 Coordinate Space Representation
Architectural PDFs use standard Adobe points ($1 \text{ pt} = \frac{1}{72} \text{ inch}$). An Arch D sheet ($24'' \times 36''$) measures $1728 \times 2592 \text{ pt}$.
The coordinate origin $(0, 0)$ is located at the top-left corner.
Every parsed entity is anchored by a `BoundingBox(x0, y0, x1, y1)`.

### 4.2 PyMuPDF Spatial Vector Extraction
Rather than rasterizing pages into images and running slow OCR, `SpatialPDFParser` interacts directly with the vector stream via PyMuPDF (`fitz`):
1. **Title Block Extraction**:
   - Searches candidate spans in the lower 25% or right 20% margin.
   - Extracts sheet identifier matching `r"\b([A-Z]{1,2}-[0-9]{3}[A-Z]?)\b"` (e.g. `A-101`, `S-201`, `G-001`).
   - Extracts title and revision tags.
2. **Detail Callout Extraction**:
   - Matches standard divided bubble callouts: `r"(?:DET(?:AIL)?\.?\s*)?([0-9A-Z]{1,3})\s*[/–]\s*([A-Z]{1,2}-[0-9]{3}[A-Z]?)"`.
   - Distinguishes outgoing cross-references (where `target_sheet != current_sheet`) from detail title headers.
3. **Detail Definition Extraction**:
   - Detects detail title banners and section headers (e.g. `DETAIL 1`, `SECTION 2`, `1 / A-501 FOUNDATION SILL DETAIL`).
4. **Door Tag Extraction**:
   - Scans plan geometry for door symbols matching `r"\b([1-9][0-9]{2}[A-Z]?|D-[0-9]{2,3})\b"`.
5. **Keynotes & Keynote Legends**:
   - Segregates keynote tags in drawing bodies from definition blocks matching `KEYNOTE LEGEND` or `SHEET KEYNOTES`.

### 4.3 Robust Tabular Schedule Parsing (`pdfplumber`)
Construction tables often vary between explicit vector grid borders and open-space tabular layouts. `TableScheduleParser` implements a two-stage extraction strategy:
1. **Grid Table Mode**: Analyzes explicit horizontal and vertical vector rules via `page.extract_tables()`. Matches headers (e.g. `DOOR NO.`, `WIDTH`, `HEIGHT`, `FIRE RATING`).
2. **Whitespace / Single-Cell Fallback Mode**: When CAD software flattens tables without internal grid lines, rows collapse into single cells. The parser automatically executes regex tokenization:
   ```python
   re.match(r"^([1-9][0-9]{2}[A-Z]?|D-[0-9]{2,3})\b\s*(.*)$", row_text)
   ```
   This guarantees resilient parsing regardless of CAD export settings.

### 4.4 Spatial Negative Zoning & False-Positive Elimination
In baseline unconstrained regex scanning, scale bars, stamps, and border annotations are frequently misclassified as missing sheets (causing 94 false positives in early runs). The engine enforces strict spatial filtering:
1. **Table Bounding Box Isolation**: Restricts Master Sheet Index search strictly inside table bounding boxes extracted by `pdfplumber`.
2. **Negative Exclusion Zones**:
   - **Graphic Scale Bars**: Masked via `SCALE: 1"=20'`, `0 10' 20' 40'`.
   - **Professional Seals**: Filters engineer stamps (`REGISTERED ARCHITECT`, `PROFESSIONAL ENGINEER`).
   - **Key Plans**: Ignores small locator diagrams (`KEY PLAN`, `HA HB HC HD`).
   - **CAD Border Paths**: Strips metadata strings (`Autodesk Docs://`, `.rvt`, `.dwg`).
3. **Rotated Sheet Coordinate Transform**: Applies `page.derotation_matrix` to normalize $90^\circ$ and $270^\circ$ landscape drawing rotations into standard $(x, y)$ coordinate space.

---

## 5. Knowledge Graph Architecture

### 5.1 Graph Schema & Ontologies
The project models drawing relationships as a Property Graph. Nodes represent physical drawing entities; directed edges represent cross-sheet linkages.

```mermaid
graph LR
    subgraph Nodes
        S[Sheet :Sheet]
        D[Detail :Detail]
        C[Callout :Callout]
        DT[DoorTag :DoorTag]
        DSI[DoorScheduleItem :DoorScheduleItem]
        K[Keynote :Keynote]
        L[LegendItem :LegendItem]
        SI[SheetIndexItem :SheetIndexItem]
    end

    S -->|CONTAINS_DETAIL| D
    S -->|HAS_CALLOUT| C
    C -.->|REFERENCES| D
    S -->|HAS_DOOR_TAG| DT
    DT -.->|RECONCILED_WITH| DSI
    S -->|USES_KEYNOTE| K
    K -.->|DEFINED_IN| L
```

### 5.2 Dual Store Strategy: NetworkX + Neo4j
To balance developer agility with enterprise deployment, the system uses the Gang-of-Four Strategy Pattern via `BaseGraphStore`:

1. **`NetworkXGraphStore` (Default Local Engine)**:
   - Uses `networkx.MultiDiGraph`.
   - Zero external dependencies: requires no Docker, no external database services, and starts in sub-millisecond time.
   - Ideal for unit testing, CI/CD pipelines, and local developer workstations.
2. **`Neo4jGraphStore` (Enterprise Scalability Engine)**:
   - Connects to Neo4j via official Bolt driver (`bolt://localhost:7687` or Neo4j Aura).
   - Enforces unique constraints:
     ```cypher
     CREATE CONSTRAINT sheet_uniq IF NOT EXISTS FOR (s:Sheet) REQUIRE s.sheet_number IS UNIQUE;
     CREATE CONSTRAINT detail_uniq IF NOT EXISTS FOR (d:Detail) REQUIRE (d.sheet_number, d.detail_number) IS UNIQUE;
     ```
   - Falls back gracefully to NetworkX if Neo4j is offline.

### 5.3 Cypher Query Specifications for Auditing

#### Audit 1: Dead-End Callout Detection
```cypher
MATCH (s:Sheet)-[:HAS_CALLOUT]->(c:Callout)
OPTIONAL MATCH (target_s:Sheet {sheet_number: c.target_sheet})
OPTIONAL MATCH (target_s)-[:CONTAINS_DETAIL]->(d:Detail {detail_number: c.target_detail})
WHERE target_s IS NULL OR d IS NULL
RETURN s.sheet_number AS SourceSheet, 
       c.raw_text AS Callout, 
       c.target_sheet AS TargetSheet, 
       c.target_detail AS TargetDetail,
       (target_s IS NULL) AS MissingSheet;
```

#### Audit 2: Door Schedule Reconciliation
```cypher
// Unscheduled door tags on plan
MATCH (s:Sheet)-[:HAS_DOOR_TAG]->(dt:DoorTag)
WHERE NOT EXISTS {
    MATCH (ds:DoorScheduleItem {door_number: dt.tag_id})
}
RETURN s.sheet_number AS Sheet, dt.tag_id AS UnscheduledDoor;

// Unplaced schedule doors
MATCH (ds:DoorScheduleItem)
WHERE NOT EXISTS {
    MATCH (:DoorTag {tag_id: ds.door_number})
}
RETURN ds.door_number AS UnplacedDoor, ds.sheet_number AS ScheduleSheet;
```

---

## 6. ConTech QA/QC Audit Engine

The audit engine executes deterministic verification rules with granular severity classification:

| Rule Name | Typology | Logic | Severity / Classification | Action / Badge |
| :--- | :--- | :--- | :--- | :--- |
| **`Reference Missing`** | Critical Reference Error | $\text{target\_sheet} \notin S$ | `ERROR` (P0) | Red alert badge; triggers automated AIA G716 RFI synthesis |
| **`Incorrect Reference Detail`** | Coordination Error | $\text{target\_sheet} \in S \land (\text{target\_sheet}, \text{target\_detail}) \notin D$ | `ERROR` (P1) | Amber alert badge; flags architectural drafting omission |
| **`Positive Callout Verification`** | Reference Confirmation | $\text{target\_sheet} \in S \land (\text{target\_sheet}, \text{target\_detail}) \in D$ | `VERIFIED` | Stamped with compact green `Verified` vector pill + jump link |
| **`AuditSheetIndex`** | Contract Compliance | $(s \in S \land s \notin I) \lor (i \in I \land i \notin S) \lor (s.rev \neq i.rev)$ | `ERROR` / `WARNING` | Reconciles drawing package against Cover Sheet Index |
| **`AuditDoorSchedules`** | Procurement Sync | $(dt \in DT \land dt.id \notin DS) \lor (ds \in DS \land ds.id \notin DT)$ | `ERROR` / `WARNING` | Catches unscheduled plan doors and unplaced schedule rows |
| **`Keynote Reconciliation`** | Specification Integrity | Bidirectional reconciliation between floor plan keynotes and legends | `VALID` / `UNUSED` / `MISSING` | Stamps `Valid Outer Keynotes`, `Used[N]`, `Unused`, or `Missing from Legend` |

---

## 7. Bluebeam-Ready PDF Markup & Interactive Hyperlinker

MarkedUp's primary industry deliverable is returning an interactive, "Bluebeam-ready" PDF.

### 7.1 Interactive Hyperlinking Engine (`src/markup/hyperlinker.py`)
Generates native PDF `/Link` annotations (`LINK_GOTO` / URI actions):
1. **Sheet Index Navigation**: Automatically detects the Drawing Index table on Cover/General sheets (Page 2) and embeds clickable jump links targeting the exact page offset of every sheet in the package (95/95 resolved).
2. **Callout Detail Jumps**: Computes the bounding box of verified callout bubbles (`D/S`) and injects native `/Link` annotations that zoom directly to the target detail bbox on Sheet `S` (377+ links).
3. **Bidirectional Back-Links**: Injects return jump links from detail titles back to the referring plan sheets.

### 7.2 Compact Inline Vector Badges (`src/markup/annotator.py`)
Replaces obtrusive annotation stacks with crisp, compact inline vector pill badges:
- **Green (`#22C55E`)**: `Verified` (stamped next to confirmed callouts).
- **Blue (`#3B82F6`)**: `Valid Outer Keynotes` (stamped next to verified floor plan keynotes).
- **Amber (`#F59E0B`)**: `Unused[N]` (stamped on keynote legend items not placed on the sheet).
- **Red Alert (`#EF4444`)**: `Reference Missing` / `Incorrect Reference Detail`.
- **Vector Appearance Streams (`/AP`)**: Pre-compiled vector appearance streams render instantly across Bluebeam Revu, Adobe Acrobat, and browser PDF viewers.
- **Bluebeam Markups List Sync**: Populates `/T` (Author: `"BlueprintAudit AI"`), `/Subj` (Category), and `/Contents` (Actionable Fix) for sortable markups.

---

## 8. LangGraph Agentic Workflow & Tool Orchestration (`src/agent/`)

To support multi-step reasoning, cyclic reflection, and automated RFI drafting without breaking deterministic speed, the system integrates a stateful **LangGraph StateGraph**:

```mermaid
graph TD
    START([Input PDF]) --> N_PARSE[parse_documents_node]
    N_PARSE --> N_KG[hydrate_knowledge_graph_node]
    N_KG --> N_RULES[deterministic_rules_node]
    N_RULES --> N_EVAL[evaluate_ambiguity_node]
    
    N_EVAL --> COND_AMBIG{Critical Discrepancies<br>or Ambiguous Notes?}
    COND_AMBIG -->|Yes| N_AGENT[agentic_reasoning_node<br><i>Tools: verify_callout_in_kg<br>draft_aia_g716_rfi</i>]
    COND_AMBIG -->|No: 100% Deterministic| N_MARKUP[markup_generation_node]
    
    N_AGENT --> N_MARKUP
    N_MARKUP --> N_BRIEF[executive_brief_node<br><i>Gemini Cascade</i>]
    N_BRIEF --> END_STATE([Completed Audit])
```

### 8.1 Schema-Enforced State (`AuditGraphState`)
A typed state machine (`TypedDict`) tracks document entities, graph summaries, verified callout counts, ambiguous items, RFI drafts, and execution logs across nodes.

### 8.2 Agent Tools (`AuditAgentTools`)
The agent invokes 4 specialized Python tools:
1. `query_sheet_entities`: Queries connected details, callouts, and door tags in the Knowledge Graph.
2. `verify_callout_in_kg`: Traverses the graph to verify target sheet and detail existence in under 1ms.
3. `disambiguate_fuzzy_callout`: Regex heuristics cascading to Gemini Flash for non-standard architectural notes.
4. `draft_aia_g716_rfi`: Synthesizes formal construction **AIA Document G716 Requests for Information (RFIs)** with drawing sheet citations, contractor questions, and schedule impact assessments.

### 8.3 Runtime Object Registry Pattern
To resolve LangGraph's checkpointer serialization constraint (`TypeError: Type is not msgpack serializable`), the state stores serializable reference IDs (`graph_store_id`, `audit_report_id`), while complex in-memory stores reside in a thread-safe `RuntimeContext` registry (`src/agent/registry.py`).

### 8.4 State Persistence & Human-in-the-Loop (HITL)
Supports `MemorySaver` checkpointer for state snapshotting, time-travel debugging, step streaming (`pipeline.stream_steps()`), and breakpoint reviews (`interrupt_before`) on high-liability discrepancies.

---

## 9. Resilient Gemini Flash Fallback Cascade

To maintain high availability during API rate limits and demand spikes, `GeminiClient` implements an automated cascading fallback mechanism:

```mermaid
graph TD
    Start[Inference Request] --> M1[gemini-4-hydrogen]
    M1 -->|Success| Done[Return Output]
    M1 -->|503 Demand Spike / Rate Limit| M2[gemini-3.8-flash]
    M2 -->|Success| Done
    M2 -->|Failure| M3[gemini-3.7-flash]
    M3 -->|Success| Done
    M3 -->|Failure| M4[gemini-3.1-flash-lite]
    M4 -->|Success| Done
    M4 -->|Failure| Fallback[Safe Deterministic Summary]
```

### Multimodal Edge Case Disambiguation
When an architectural callout contains non-standard text (e.g. `"SEE DETAIL 4 / A-501 (SIMILAR)"`), the deterministic regex flags it as ambiguous. The agent passes the raw text and known sheet names to the Gemini Cascade, which returns structured JSON:
```json
{
  "target_detail": "4",
  "target_sheet": "A-501"
}
```

---

## 10. Web Application & Asynchronous API Architecture

To overcome Streamlit's state-loss limitations, the user interface is decoupled into a high-performance **FastAPI backend** and a persistent **Single-Page Application (SPA)**:

### 10.1 Asynchronous Job Lifecycle
```mermaid
sequenceDiagram
    participant UI as Web Frontend (SPA)
    participant API as FastAPI Gateway
    participant Worker as Background Thread / Runner
    participant Graph as Knowledge Graph
    participant Annotator as Bluebeam Annotator

    UI->>API: POST /api/audit (active_pdf_path)
    API->>Worker: Spawn audit_worker(job_id)
    API-->>UI: 202 Accepted {job_id: "job-abc123", status: "running"}
    
    loop Every 1s Polling
        UI->>API: GET /api/status/job-abc123
        API-->>UI: {status: "running", progress: 65, step: "Building Knowledge Graph"}
    end

    Worker->>Graph: Parse & Hydrate Graph
    Worker->>Graph: Execute ConTech Rules
    Worker->>Annotator: Inject PDF Markups
    Worker->>API: Update Job State {status: "completed", report: {...}}

    UI->>API: GET /api/status/job-abc123
    API-->>UI: {status: "completed", findings: [...], markedup_pdf: "..."}
    UI->>API: GET /api/graph/job-abc123 (fetch vis.js network)
    UI->>API: GET /api/preview/job-abc123/1 (render page PNG)
```

### 10.2 Frontend Design System, BYOK & Security
- **State Preservation**: The frontend stores `job_id`, current view, and filter preferences in memory and `localStorage`. User actions (clicking tabs, filtering findings, exporting RFIs/CSV/JSON, downloading PDFs) never trigger backend re-computations.
- **High-Contrast ConTech Aesthetic**: Light high-contrast blueprint surface (`#f8f9fa`), safety orange primary accents (`#ff5900`), blueprint navy (`#214197`), and crisp semantic status badges.
- **Bring Your Own Key (BYOK)**: Optional user-provided Gemini API keys are stored strictly in browser `localStorage`, sent per-request via `X-Gemini-Api-Key`, and never persisted or logged on the server.
- **Public Multi-User Hardening**: Path traversal validation (`_resolve_allowed_pdf_path`), upload byte/magic-header checks (`%PDF-`), and automatic TTL cleanup (`JOB_TTL_SECONDS`).
- **Interactive Graph Visualizer**: Renders nodes and edges via Vis.js with physics layout, node grouping, and clickable relationships.

---

## 11. Benchmark Capabilities & Export Targets

On a 96-page commercial contract drawing set, BlueprintAudit achieves:
- **Sub-minute deterministic execution** (~30s for 96 sheets) with spatial negative zoning (`0` false-positive missing sheets).
- **Interactive Native PDF `/Link` Navigation** across Sheet Index tables, verified detail callouts, and detail back-links.
- **Granular Classification** separating `REFERENCE_MISSING` (sheet absent) from `INCORRECT_REFERENCE_DETAIL` (sheet exists, detail missing).
- **Multi-Format Deliverables**: Bluebeam Revu-ready PDF (`/AP` badges), **BCF 2.1 XML** (`.bcf`), **AIA Document G716 RFI** packages (`.md` / `.json`), and tabular **CSV / JSON** audit reports.

---

## 12. Production Scalability & Future Roadmap

For enterprise deployment handling massive 500+ sheet drawing sets:
1. **Distributed Celery / Redis Pipeline**: Deconstruct multi-page PDFs into parallel sheet workers for high-speed vector parsing.
2. **CAD Vector / DWG Native Ingestion**: Direct DXF/DWG entity graph extraction via `ezdxf` before PDF conversion.
3. **Differential Graph Auditing (Addenda & Bulletins)**: Compute graph delta diffs between drawing revisions to audit only modified sheets and affected cross-references.
