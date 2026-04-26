"""
app.py — DDR Report Generator | Streamlit Web App
==================================================
Upload Inspection + Thermal PDFs → AI generates DDR → Download PDF
"""

import streamlit as st
import os
import sys
import json
import tempfile
import shutil
import time
import threading
from pathlib import Path
from datetime import datetime
from io import StringIO

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="DDR Report Generator",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    /* Main background */
    .stApp { background-color: #0f1117; }

    /* Header */
    .main-header {
        background: linear-gradient(135deg, #1A2B4A 0%, #2E5FA3 100%);
        padding: 2rem 2.5rem;
        border-radius: 12px;
        margin-bottom: 2rem;
        text-align: center;
    }
    .main-header h1 { color: white; font-size: 2.2rem; margin: 0; font-weight: 700; }
    .main-header p { color: #BBCCEE; margin: 0.5rem 0 0 0; font-size: 1rem; }

    /* Upload zones */
    .upload-card {
        background: #1e2130;
        border: 2px dashed #2E5FA3;
        border-radius: 10px;
        padding: 1.5rem;
        text-align: center;
        margin-bottom: 1rem;
        transition: border-color 0.3s;
    }
    .upload-card:hover { border-color: #4A8FE0; }
    .upload-label { color: #BBCCEE; font-size: 0.85rem; margin-top: 0.5rem; }

    /* Status badges */
    .badge-success {
        background: #1a4a2e; color: #4ade80;
        padding: 0.2rem 0.7rem; border-radius: 20px;
        font-size: 0.8rem; font-weight: 600;
    }
    .badge-error {
        background: #4a1a1a; color: #f87171;
        padding: 0.2rem 0.7rem; border-radius: 20px;
        font-size: 0.8rem; font-weight: 600;
    }
    .badge-running {
        background: #1a3a4a; color: #60a5fa;
        padding: 0.2rem 0.7rem; border-radius: 20px;
        font-size: 0.8rem; font-weight: 600;
    }

    /* Agent cards */
    .agent-card {
        background: #1e2130;
        border-left: 4px solid #2E5FA3;
        border-radius: 6px;
        padding: 0.8rem 1rem;
        margin: 0.4rem 0;
    }
    .agent-card.done { border-left-color: #4ade80; }
    .agent-card.running { border-left-color: #60a5fa; }
    .agent-card.waiting { border-left-color: #374151; opacity: 0.5; }

    /* Metric cards */
    .metric-card {
        background: #1e2130;
        border-radius: 8px;
        padding: 1rem;
        text-align: center;
        border: 1px solid #2E5FA3;
    }
    .metric-value { color: white; font-size: 1.8rem; font-weight: 700; }
    .metric-label { color: #BBCCEE; font-size: 0.8rem; margin-top: 0.2rem; }

    /* Download button */
    .stDownloadButton button {
        background: linear-gradient(135deg, #2E5FA3, #1A2B4A) !important;
        color: white !important;
        border: none !important;
        border-radius: 8px !important;
        padding: 0.7rem 2rem !important;
        font-size: 1rem !important;
        font-weight: 600 !important;
        width: 100% !important;
    }

    /* Sidebar */
    .sidebar-section {
        background: #1e2130;
        border-radius: 8px;
        padding: 1rem;
        margin-bottom: 1rem;
    }
    .sidebar-section h4 { color: #BBCCEE; margin: 0 0 0.5rem 0; font-size: 0.9rem; }

    /* Log box */
    .log-box {
        background: #0d1117;
        border: 1px solid #2E5FA3;
        border-radius: 6px;
        padding: 1rem;
        font-family: monospace;
        font-size: 0.8rem;
        color: #9ca3af;
        max-height: 300px;
        overflow-y: auto;
    }

    /* Hide streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
</style>
""", unsafe_allow_html=True)


# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="main-header">
    <h1>🏢 DDR Report Generator</h1>
    <p>AI-powered Detailed Diagnostic Report from Inspection + Thermal PDFs</p>
    <p style="font-size:0.8rem; color:#8899BB; margin-top:0.5rem;">
        Powered by CrewAI · Gemini 2.0 Flash · Multi-Agent Pipeline
    </p>
</div>
""", unsafe_allow_html=True)


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### ⚙️ Configuration")

    st.markdown('<div class="sidebar-section"><h4>🤖 AI Model</h4></div>',
                unsafe_allow_html=True)

    llm_choice = st.selectbox(
        "Select LLM",
        ["gemini/gemini-2.0-flash", "ollama/qwen3:4b", "ollama/llama3.2",
         "deepseek/deepseek-chat"],
        index=0,
        help="Gemini recommended for best results"
    )

    api_key = ""
    if "gemini" in llm_choice:
        api_key = st.text_input(
            "Gemini API Key",
            type="password",
            placeholder="AIza...",
            help="Free key at aistudio.google.com"
        )
        st.markdown(
            "[Get free Gemini key →](https://aistudio.google.com)",
            unsafe_allow_html=False
        )
    elif "deepseek" in llm_choice:
        api_key = st.text_input(
            "DeepSeek API Key",
            type="password",
            placeholder="sk-..."
        )
    elif "ollama" in llm_choice:
        st.info("Make sure Ollama is running locally:\n`ollama serve`")

    st.markdown("---")
    st.markdown("### 📋 How It Works")
    st.markdown("""
1. **Upload** both PDF reports
2. **Configure** your AI model
3. **Generate** — 4 AI agents run:
   - 🔍 Inspection Analyst
   - 🌡️ Thermal Specialist
   - 🧠 Diagnostic Lead
   - ✍️ Report Writer
4. **Download** your DDR PDF
    """)

    st.markdown("---")
    st.markdown("### 📊 Report Sections")
    sections = [
        "1. Property Issue Summary",
        "2. Area-wise Observations",
        "3. Probable Root Causes",
        "4. Severity Assessment",
        "5. Recommended Actions",
        "6. Additional Notes",
        "7. Missing / Unclear Info",
    ]
    for s in sections:
        st.markdown(f"<small style='color:#9ca3af'>{s}</small>",
                    unsafe_allow_html=True)


# ── Main layout ───────────────────────────────────────────────────────────────
col1, col2 = st.columns(2)

with col1:
    st.markdown("#### 📄 Inspection Report PDF")
    inspection_file = st.file_uploader(
        "Upload Inspection Report",
        type=["pdf"],
        key="inspection",
        label_visibility="collapsed"
    )
    if inspection_file:
        st.success(f"✅ {inspection_file.name} ({inspection_file.size // 1024} KB)")

with col2:
    st.markdown("#### 🌡️ Thermal Report PDF")
    thermal_file = st.file_uploader(
        "Upload Thermal Report",
        type=["pdf"],
        key="thermal",
        label_visibility="collapsed"
    )
    if thermal_file:
        st.success(f"✅ {thermal_file.name} ({thermal_file.size // 1024} KB)")

st.markdown("---")


# ── Generate button ───────────────────────────────────────────────────────────
def validate_inputs():
    errors = []
    if not inspection_file:
        errors.append("Inspection Report PDF is required")
    if not thermal_file:
        errors.append("Thermal Report PDF is required")
    if "gemini" in llm_choice and not api_key:
        errors.append("Gemini API key is required")
    if "deepseek" in llm_choice and not api_key:
        errors.append("DeepSeek API key is required")
    return errors


col_btn1, col_btn2, col_btn3 = st.columns([1, 2, 1])
with col_btn2:
    generate_clicked = st.button(
        "🚀 Generate DDR Report",
        use_container_width=True,
        type="primary"
    )

# ── Session state ─────────────────────────────────────────────────────────────
if "result_pdf" not in st.session_state:
    st.session_state.result_pdf = None
if "run_summary" not in st.session_state:
    st.session_state.run_summary = None
if "run_logs" not in st.session_state:
    st.session_state.run_logs = []
if "error_msg" not in st.session_state:
    st.session_state.error_msg = None


# ── Pipeline runner ───────────────────────────────────────────────────────────
def run_pipeline_streamlit(inspection_path, thermal_path, output_pdf,
                            llm, api_key_val):
    """Run the pipeline and capture logs."""
    import io as _io

    # Set API keys
    if "gemini" in llm and api_key_val:
        os.environ["GEMINI_API_KEY"] = api_key_val
    if "deepseek" in llm and api_key_val:
        os.environ["DEEPSEEK_API_KEY"] = api_key_val

    # Add project to path
    sys.path.insert(0, str(Path(__file__).parent))

    from pipeline_executor import run_pipeline
    run_pipeline(
        inspection_pdf=inspection_path,
        thermal_pdf=thermal_path,
        output_pdf=output_pdf,
        llm=llm,
    )


# ── Main generation flow ──────────────────────────────────────────────────────
if generate_clicked:
    errors = validate_inputs()
    if errors:
        for e in errors:
            st.error(f"❌ {e}")
    else:
        st.session_state.result_pdf = None
        st.session_state.run_summary = None
        st.session_state.error_msg = None

        # Save uploaded files to temp dir
        tmpdir = tempfile.mkdtemp(prefix="ddr_")
        insp_path = os.path.join(tmpdir, "inspection.pdf")
        therm_path = os.path.join(tmpdir, "thermal.pdf")
        output_path = os.path.join(tmpdir, "DDR_Report.pdf")

        with open(insp_path, "wb") as f:
            f.write(inspection_file.getbuffer())
        with open(therm_path, "wb") as f:
            f.write(thermal_file.getbuffer())

        # ── Agent progress UI ──────────────────────────────────────────────
        st.markdown("### 🤖 Agent Pipeline Running...")

        agents_status = {
            "inspection_analyst": "running",
            "thermal_specialist": "waiting",
            "diagnostic_lead":    "waiting",
            "report_writer":      "waiting",
        }

        agent_labels = {
            "inspection_analyst": "🔍 Inspection Analyst — Reading inspection report",
            "thermal_specialist": "🌡️ Thermal Specialist — Analyzing thermal scans",
            "diagnostic_lead":    "🧠 Diagnostic Lead — Merging & assessing findings",
            "report_writer":      "✍️ Report Writer — Generating final DDR PDF",
        }

        progress_bar = st.progress(0, text="Starting pipeline...")
        agent_placeholders = {}
        for key in agents_status:
            agent_placeholders[key] = st.empty()

        status_text = st.empty()
        log_placeholder = st.empty()

        def render_agents(statuses):
            for key, ph in agent_placeholders.items():
                s = statuses[key]
                icon = "✅" if s == "done" else ("⏳" if s == "running" else "⬜")
                css = s  # done / running / waiting
                ph.markdown(
                    f'<div class="agent-card {css}">{icon} {agent_labels[key]}</div>',
                    unsafe_allow_html=True
                )

        render_agents(agents_status)

        # Capture stdout for logs
        log_lines = []
        original_stdout = sys.stdout

        class StreamCapture:
            def write(self, text):
                original_stdout.write(text)
                if text.strip():
                    log_lines.append(text.rstrip())
            def flush(self):
                original_stdout.flush()

        sys.stdout = StreamCapture()

        try:
            # Phase 1: Inspection + Thermal agents
            progress_bar.progress(10, text="Step 1/4 — Extracting PDFs...")
            status_text.info("📄 Extracting text and images from both PDFs...")

            agents_status["inspection_analyst"] = "running"
            render_agents(agents_status)

            # Run actual pipeline
            import importlib
            if "pipeline_executor" in sys.modules:
                importlib.reload(sys.modules["pipeline_executor"])

            sys.path.insert(0, str(Path(__file__).parent))

            # Set env
            if "gemini" in llm_choice and api_key:
                os.environ["GEMINI_API_KEY"] = api_key
            if "deepseek" in llm_choice and api_key:
                os.environ["DEEPSEEK_API_KEY"] = api_key

            from pipeline_executor import (
                run_pipeline as _run,
                extract_json_from_text,
                build_image_map,
                build_image_summary
            )
            from extractor import extract_document
            from agents import build_agents
            from tasks import (
                build_task_inspection,
                build_task_thermal,
                build_task_merge,
                build_task_review
            )
            from report_renderer import render_ddr_pdf
            from crewai import Crew, Process
            import json as _json

            workspace = Path(tmpdir) / "workspace"
            workspace.mkdir(exist_ok=True)

            # ── Step 1: Extract ───────────────────────────────────────────
            progress_bar.progress(15, text="Extracting inspection PDF...")
            status_text.info("📄 Extracting inspection report...")
            insp_data = extract_document(
                insp_path, str(workspace / "images_inspection"), "inspection"
            )

            progress_bar.progress(25, text="Extracting thermal PDF...")
            status_text.info("🌡️ Extracting thermal report...")
            therm_data = extract_document(
                therm_path, str(workspace / "images_thermal"), "thermal"
            )

            insp_img_summary  = build_image_summary(insp_data["images"],  "inspection")
            therm_img_summary = build_image_summary(therm_data["images"], "thermal")
            image_map = build_image_map(insp_data, therm_data)

            agents_status["inspection_analyst"] = "running"
            agents_status["thermal_specialist"] = "running"
            render_agents(agents_status)

            # ── Step 2: Agent Phase 1 ─────────────────────────────────────
            progress_bar.progress(35, text="Step 2/4 — AI agents analyzing documents...")
            status_text.info("🤖 Inspection Analyst and Thermal Specialist working...")

            all_agents = build_agents(llm=llm_choice)

            task_insp = build_task_inspection(
                all_agents["inspection_analyst"],
                insp_data["full_text"],
                insp_img_summary
            )
            task_therm = build_task_thermal(
                all_agents["thermal_specialist"],
                therm_data["full_text"],
                therm_img_summary
            )

            crew1 = Crew(
                agents=[all_agents["inspection_analyst"],
                        all_agents["thermal_specialist"]],
                tasks=[task_insp, task_therm],
                process=Process.sequential,
                verbose=True,
                memory=False,
            )
            crew1.kickoff()

            agents_status["inspection_analyst"] = "done"
            agents_status["thermal_specialist"] = "done"
            render_agents(agents_status)

            # Parse outputs
            import re as _re

            def strip_think(t):
                return _re.sub(r'<think>.*?</think>', '', t,
                               flags=_re.DOTALL).strip()

            insp_out = strip_think(
                str(task_insp.output.raw) if task_insp.output else ""
            )
            therm_out = strip_think(
                str(task_therm.output.raw) if task_therm.output else ""
            )

            insp_json = extract_json_from_text(insp_out) or {
                "document_type": "Inspection Report",
                "areas_observed": [],
                "key_issues": ["Extraction failed"],
                "general_notes": insp_data["full_text"][:500],
                "data_gaps": ["JSON parse failed"]
            }
            therm_json = extract_json_from_text(therm_out) or {
                "document_type": "Thermal Report",
                "areas_observed": [],
                "key_thermal_issues": ["Extraction failed"],
                "general_notes": therm_data["full_text"][:500],
                "data_gaps": ["JSON parse failed"]
            }

            # Save intermediates
            with open(workspace / "inspection_structured.json", "w") as f:
                _json.dump(insp_json, f, indent=2)
            with open(workspace / "thermal_structured.json", "w") as f:
                _json.dump(therm_json, f, indent=2)

            # ── Step 3: Merge ─────────────────────────────────────────────
            progress_bar.progress(60, text="Step 3/4 — Merging findings...")
            status_text.info("🧠 Diagnostic Lead merging and assessing severity...")
            agents_status["diagnostic_lead"] = "running"
            render_agents(agents_status)

            task_merge = build_task_merge(
                all_agents["diagnostic_lead"],
                _json.dumps(insp_json, indent=2),
                _json.dumps(therm_json, indent=2)
            )
            crew2 = Crew(
                agents=[all_agents["diagnostic_lead"]],
                tasks=[task_merge],
                process=Process.sequential,
                verbose=True,
                memory=False,
            )
            crew2.kickoff()

            merge_out = strip_think(
                str(task_merge.output.raw) if task_merge.output else ""
            )
            ddr_json = extract_json_from_text(merge_out) or {
                "property_issue_summary": "Merge step failed — see notes.",
                "area_wise_observations": [],
                "probable_root_causes": [],
                "severity_assessment": [],
                "recommended_actions": [],
                "additional_notes": [insp_data["full_text"][:300]],
                "missing_or_unclear_info": ["Merge failed"],
                "conflicts_found": []
            }

            agents_status["diagnostic_lead"] = "done"
            render_agents(agents_status)

            # ── Step 4: Review ────────────────────────────────────────────
            progress_bar.progress(78, text="Step 4/4 — Final review and PDF render...")
            status_text.info("✍️ Report Writer doing final quality check...")
            agents_status["report_writer"] = "running"
            render_agents(agents_status)

            task_review = build_task_review(
                all_agents["report_writer"],
                _json.dumps(ddr_json, indent=2)
            )
            crew3 = Crew(
                agents=[all_agents["report_writer"]],
                tasks=[task_review],
                process=Process.sequential,
                verbose=True,
                memory=False,
            )
            crew3.kickoff()

            review_out = strip_think(
                str(task_review.output.raw) if task_review.output else ""
            )
            final_ddr = extract_json_from_text(review_out) or ddr_json

            # Save final JSON and image map
            with open(workspace / "ddr_merged.json", "w") as f:
                _json.dump(final_ddr, f, indent=2)
            with open(workspace / "image_map.json", "w") as f:
                _json.dump(image_map, f, indent=2)

            # ── Render PDF ────────────────────────────────────────────────
            progress_bar.progress(90, text="Rendering PDF...")
            status_text.info("📑 Rendering final DDR PDF...")

            render_ddr_pdf(
                ddr=final_ddr,
                image_map=image_map,
                output_path=output_path,
                report_title="Detailed Diagnostic Report (DDR)"
            )

            agents_status["report_writer"] = "done"
            render_agents(agents_status)

            # Done!
            if os.path.exists(output_path):
                with open(output_path, "rb") as f:
                    st.session_state.result_pdf = f.read()

                st.session_state.run_summary = {
                    "areas":      len(final_ddr.get("area_wise_observations", [])),
                    "causes":     len(final_ddr.get("probable_root_causes", [])),
                    "actions":    len(final_ddr.get("recommended_actions", [])),
                    "images":     len(image_map),
                    "insp_pages": len(insp_data["pages"]),
                    "therm_pages": len(therm_data["pages"]),
                    "severity_high":   sum(1 for s in final_ddr.get("severity_assessment", [])
                                           if "high" in str(s.get("severity","")).lower()),
                    "severity_medium": sum(1 for s in final_ddr.get("severity_assessment", [])
                                           if "medium" in str(s.get("severity","")).lower()),
                    "severity_low":    sum(1 for s in final_ddr.get("severity_assessment", [])
                                           if "low" in str(s.get("severity","")).lower()),
                }

            progress_bar.progress(100, text="✅ DDR Report Complete!")
            status_text.success("✅ DDR Report generated successfully!")
            st.session_state.run_logs = log_lines[-50:]  # keep last 50 lines

        except Exception as e:
            import traceback
            sys.stdout = original_stdout
            st.session_state.error_msg = str(e)
            st.session_state.run_logs = log_lines
            progress_bar.progress(100, text="❌ Pipeline failed")
            status_text.error(f"❌ Error: {e}")
            with st.expander("🔍 Full traceback"):
                st.code(traceback.format_exc())
        finally:
            sys.stdout = original_stdout
            try:
                shutil.rmtree(tmpdir, ignore_errors=True)
            except Exception:
                pass

        # Show logs
        if log_lines:
            with st.expander("📋 Pipeline Logs"):
                st.code("\n".join(log_lines[-50:]), language="bash")


# ── Results section ───────────────────────────────────────────────────────────
if st.session_state.result_pdf:
    st.markdown("---")
    st.markdown("### 🎉 Your DDR Report is Ready!")

    # Metrics row
    s = st.session_state.run_summary or {}
    m1, m2, m3, m4, m5 = st.columns(5)
    with m1:
        st.markdown(f"""<div class="metric-card">
            <div class="metric-value">{s.get('areas', '—')}</div>
            <div class="metric-label">Areas Analysed</div>
        </div>""", unsafe_allow_html=True)
    with m2:
        st.markdown(f"""<div class="metric-card">
            <div class="metric-value">{s.get('images', '—')}</div>
            <div class="metric-label">Images Extracted</div>
        </div>""", unsafe_allow_html=True)
    with m3:
        st.markdown(f"""<div class="metric-card">
            <div class="metric-value" style="color:#f87171">{s.get('severity_high', 0)}</div>
            <div class="metric-label">High Severity</div>
        </div>""", unsafe_allow_html=True)
    with m4:
        st.markdown(f"""<div class="metric-card">
            <div class="metric-value" style="color:#fb923c">{s.get('severity_medium', 0)}</div>
            <div class="metric-label">Medium Severity</div>
        </div>""", unsafe_allow_html=True)
    with m5:
        st.markdown(f"""<div class="metric-card">
            <div class="metric-value">{s.get('actions', '—')}</div>
            <div class="metric-label">Recommended Actions</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Download button
    col_d1, col_d2, col_d3 = st.columns([1, 2, 1])
    with col_d2:
        filename = f"DDR_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        st.download_button(
            label="⬇️ Download DDR Report PDF",
            data=st.session_state.result_pdf,
            file_name=filename,
            mime="application/pdf",
            use_container_width=True
        )
        st.caption(f"📄 File size: {len(st.session_state.result_pdf) // 1024} KB")

elif st.session_state.error_msg:
    st.error(f"Pipeline failed: {st.session_state.error_msg}")


# ── Empty state ───────────────────────────────────────────────────────────────
if not inspection_file and not thermal_file and not st.session_state.result_pdf:
    st.markdown("""
    <div style="text-align:center; padding:3rem; color:#6b7280;">
        <div style="font-size:3rem">📋</div>
        <div style="font-size:1.1rem; margin-top:1rem; color:#9ca3af;">
            Upload your Inspection and Thermal PDFs above to get started
        </div>
        <div style="font-size:0.85rem; margin-top:0.5rem; color:#6b7280;">
            The AI will extract, analyze, and merge both documents into a structured DDR report
        </div>
    </div>
    """, unsafe_allow_html=True)
