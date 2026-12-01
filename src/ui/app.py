"""
Streamlit Dashboard for BlueprintAudit AI.
Visualizes drawing set audits, interactive knowledge graph, and Bluebeam-ready markups.
"""

import os
import sys
from pathlib import Path
import streamlit as st
import pymupdf
from pyvis.network import Network
import streamlit.components.v1 as components

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from src.pipeline import BlueprintAuditPipeline
from src.generator import SyntheticDrawingGenerator
from src.config import OUTPUT_DIR, GEMINI_MODELS, GRAPH_BACKEND
from src.models import AuditSeverity

# Streamlit Page Config
st.set_page_config(
    page_title="BlueprintAudit AI | Construction Drawing QA/QC",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Styling (ConTech Palette)
st.markdown("""
<style>
    .metric-card {
        background-color: #ffffff;
        border-radius: 8px;
        padding: 16px;
        border: 2px solid #101828;
        border-left: 6px solid #ff5900;
        box-shadow: 0 3px 0 0 #101828;
    }
    .badge-error {
        background-color: #fee2e2;
        color: #b91c1c;
        padding: 4px 8px;
        border-radius: 4px;
        font-weight: 700;
        font-size: 0.82rem;
        border: 1px solid #b91c1c;
    }
    .badge-warning {
        background-color: #fef3c7;
        color: #b45309;
        padding: 4px 8px;
        border-radius: 4px;
        font-weight: 700;
        font-size: 0.82rem;
        border: 1px solid #b45309;
    }
</style>
""", unsafe_allow_html=True)


def main():
    st.title("BlueprintAudit")
    st.caption("Open-Source QA/QC Audit Layer & Knowledge Graph for Construction Drawings (Alternative to MarkedUp.io)")

    # Sidebar
    st.sidebar.header("System Configuration")
    backend_choice = st.sidebar.selectbox("Knowledge Graph Store", ["NetworkX (In-Memory)", "Neo4j (Enterprise)"])
    backend_key = "neo4j" if "Neo4j" in backend_choice else "networkx"

    st.sidebar.markdown("---")
    st.sidebar.subheader("Gemini Fallback Cascade")
    for idx, model in enumerate(GEMINI_MODELS):
        st.sidebar.text(f"{idx + 1}. {model}")

    st.sidebar.markdown("---")
    st.sidebar.subheader("Input Drawing Set")

    action_mode = st.sidebar.radio(
        "Choose PDF Source:",
        ["Use Synthetic Drawing Set (with injected errors)", "Upload Custom PDF"]
    )

    pdf_to_process = None

    if action_mode == "Use Synthetic Drawing Set (with injected errors)":
        if st.sidebar.button("Generate & Load Synthetic CAD Set", type="primary"):
            with st.spinner("Generating 4-sheet CAD drawing set..."):
                gen_path = OUTPUT_DIR / "sample_cad_set.pdf"
                generator = SyntheticDrawingGenerator(str(gen_path))
                generator.generate()
                st.session_state["pdf_path"] = str(gen_path)
                st.sidebar.success("Sample drawing set ready!")
    else:
        uploaded = st.sidebar.file_uploader("Upload Architectural Drawing PDF", type=["pdf"])
        if uploaded:
            save_path = OUTPUT_DIR / uploaded.name
            with open(save_path, "wb") as f:
                f.write(uploaded.getbuffer())
            st.session_state["pdf_path"] = str(save_path)
            st.sidebar.success("PDF uploaded!")

    # Check if a drawing set is active in session
    active_pdf = st.session_state.get("pdf_path")
    if not active_pdf or not Path(active_pdf).exists():
        st.info("Please click **'Generate & Load Synthetic CAD Set'** in the sidebar (or upload your own PDF) to begin the audit.")
        return

    # Run Pipeline Button or Auto-run
    if st.button("Run Comprehensive Drawing Audit", type="primary"):
        with st.spinner("Executing Document AI, Knowledge Graph Linkage & Bluebeam Markup..."):
            pipeline = BlueprintAuditPipeline(graph_backend=backend_key)
            report, graph_store, markedup_pdf = pipeline.process(active_pdf)
            st.session_state["report"] = report
            st.session_state["graph_store"] = graph_store
            st.session_state["markedup_pdf"] = markedup_pdf
            st.success("Audit complete!")

    report = st.session_state.get("report")
    graph_store = st.session_state.get("graph_store")
    markedup_pdf = st.session_state.get("markedup_pdf")

    if not report:
        st.markdown(f"**Loaded Drawing File:** `{Path(active_pdf).name}`")
        st.write("Click the button above to run the full audit pipeline.")
        return

    # Top KPI Cards
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.metric("Sheets Analyzed", report.total_sheets)
    with col2:
        st.metric("Critical Errors", report.summary.get("errors", 0))
    with col3:
        st.metric("Warnings", report.summary.get("warnings", 0))
    with col4:
        st.metric("Broken Callouts", report.summary.get("dead_end_callouts", 0))
    with col5:
        st.metric("Schedule Mismatches", report.summary.get("door_schedule_mismatches", 0))

    # Tabs
    tab_audit, tab_graph, tab_pdf = st.tabs([
        "QA/QC Audit Findings",
        "Knowledge Graph Explorer",
        "Bluebeam-Ready Marked-Up PDF"
    ])

    # Tab 1: Findings Table
    with tab_audit:
        st.subheader("Audited Discrepancies & Recommendations")

        # Executive summary
        with st.expander("Executive Risk Brief (AI Synthesized)", expanded=True):
            pipeline = BlueprintAuditPipeline(graph_backend=backend_key)
            exec_summary = pipeline.audit_engine.generate_executive_summary(report)
            st.write(exec_summary)

        for finding in report.findings:
            badge_class = "badge-error" if finding.severity == AuditSeverity.ERROR else "badge-warning"
            with st.container():
                st.markdown(f"""
                <div style="border: 2px solid #101828; border-radius: 8px; padding: 14px; margin-bottom: 12px; background: white; box-shadow: 0 3px 0 0 #101828;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                        <span class="{badge_class}">{finding.severity.value}</span>
                        <span style="color: #64748b; font-size: 0.85rem;">ID: <b>{finding.id}</b> | Sheet: <b>{finding.sheet_number}</b> (Page {finding.page_index + 1})</span>
                    </div>
                    <div style="font-size: 1rem; font-weight: 600; color: #101828; margin-bottom: 6px;">
                        {finding.message}
                    </div>
                    <div style="font-size: 0.9rem; color: #9a3412; background: #fff8f1; border: 1px solid #fed7aa; padding: 8px 12px; border-radius: 6px;">
                        <b>Actionable Fix:</b> {finding.suggested_fix}
                    </div>
                </div>
                """, unsafe_allow_html=True)

    # Tab 2: Interactive Knowledge Graph
    with tab_graph:
        st.subheader("Construction Drawing Entity Knowledge Graph")
        st.write("Entities (Sheets, Details, Callouts, Door Tags, Schedules, Keynotes) linked by cross-sheet relations.")

        if graph_store:
            graph_data = graph_store.export_graph_data()
            net = Network(height="600px", width="100%", bgcolor="#ffffff", font_color="#1e293b", directed=True)

            for node in graph_data["nodes"]:
                net.add_node(
                    node["id"],
                    label=node["label"],
                    title=node["title"],
                    color=node["color"],
                    size=20 if node["group"] == "Sheet" else 14
                )

            for edge in graph_data["edges"]:
                net.add_edge(edge["from"], edge["to"], title=edge["label"], label=edge["label"])

            net.set_options("""
            {
              "physics": {
                "barnesHut": {
                  "gravitationalConstant": -4000,
                  "springLength": 95,
                  "springConstant": 0.04
                }
              }
            }
            """)

            html_path = OUTPUT_DIR / "graph_vis.html"
            net.save_graph(str(html_path))
            with open(html_path, "r", encoding="utf-8") as f:
                html_content = f.read()
            components.html(html_content, height=620)

    # Tab 3: Bluebeam Marked-Up PDF Preview & Download
    with tab_pdf:
        st.subheader("Bluebeam Revu-Ready Marked-Up Drawing Package")
        st.write("This PDF contains native annotation appearance streams (`/AP`), redlines, callouts, and comments that open directly in Bluebeam Revu's Markups List.")

        if markedup_pdf and Path(markedup_pdf).exists():
            with open(markedup_pdf, "rb") as f:
                pdf_bytes = f.read()

            st.download_button(
                label="⬇ Download Bluebeam-Ready Marked-Up PDF",
                data=pdf_bytes,
                file_name="BlueprintAudit_MarkedUp_Drawing_Set.pdf",
                mime="application/pdf",
                type="primary"
            )

            # Render Page 2 (Floor Plan where errors were marked)
            doc = pymupdf.open(markedup_pdf)
            st.markdown("#### Preview of Audited Floor Plan (Sheet A-101 with Redlines & Badges):")
            if len(doc) >= 2:
                page = doc[1]  # Sheet A-101
                pix = page.get_pixmap(dpi=150)
                img_path = OUTPUT_DIR / "page_2_preview.png"
                pix.save(str(img_path))
                st.image(str(img_path), use_container_width=True)
            doc.close()


if __name__ == "__main__":
    main()
