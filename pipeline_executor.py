# pipeline_executor.py
"""
pipeline_executor.py  ← THE CORE FIX

WHY THIS FILE EXISTS:
  Local LLMs (llama3.1, qwen, mistral via ollama) do NOT reliably execute
  tool calls. They describe what they would do instead of doing it.
  
  This was the exact failure in the original run:
    Agent: "I will call pdf_extractor with these params: ..."
    [nothing actually happens, no files written, no PDF created]

HOW THIS FIXES IT:
  1. PDF extraction  → called directly in Python (guaranteed)
  2. Agent reasoning → LLM reads text, outputs JSON (what LLMs are good at)
  3. JSON parsing    → extracted from agent output with fallback strategies
  4. File saving     → called directly in Python (guaranteed)
  5. PDF rendering   → called directly in Python (guaranteed)

  The LLM only does step 2. Everything else is deterministic Python.
"""

import json
import re
import os
from pathlib import Path

from crewai import Crew, Process

from extractor import extract_document
from report_renderer import render_ddr_pdf
from agents import build_agents
from tasks import (
    build_task_inspection,
    build_task_thermal,
    build_task_merge,
    build_task_review,
)


# ── JSON extraction helpers ───────────────────────────────────────────────────

def extract_json_from_text(text: str) -> dict | None:
    """
    Robustly extract a JSON object from LLM output.
    Handles: raw JSON, ```json fences, JSON embedded in prose,
    and qwen3 <think>...</think> reasoning blocks.
    """
    if not text:
        return None

    # Strip qwen3 thinking blocks <think>...</think>
    text = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL).strip()

    # Strategy 1: strip markdown fences
    cleaned = text.strip()
    if "```" in cleaned:
        # Extract content between first ``` and last ```
        parts = cleaned.split("```")
        for part in parts:
            part = part.strip()
            if part.startswith("json"):
                part = part[4:].strip()
            if part.startswith("{"):
                try:
                    return json.loads(part)
                except json.JSONDecodeError:
                    pass

    # Strategy 2: find first { ... } block
    start = cleaned.find("{")
    if start != -1:
        # Find the matching closing brace
        depth = 0
        for i, ch in enumerate(cleaned[start:], start):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    candidate = cleaned[start:i+1]
                    try:
                        return json.loads(candidate)
                    except json.JSONDecodeError:
                        # Try to fix common LLM JSON mistakes
                        fixed = fix_common_json_errors(candidate)
                        try:
                            return json.loads(fixed)
                        except json.JSONDecodeError:
                            break

    # Strategy 3: direct parse
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    return None


def fix_common_json_errors(text: str) -> str:
    """Fix common JSON mistakes made by LLMs."""
    # Remove trailing commas before } or ]
    text = re.sub(r',\s*([}\]])', r'\1', text)
    # Fix single quotes used instead of double quotes (simple cases)
    # Replace unquoted keys
    text = re.sub(r'(\{|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*:', r'\1 "\2":', text)
    return text


def build_fallback_inspection_json(text: str) -> dict:
    """Last resort: build a basic structured dict from raw text."""
    return {
        "document_type": "Inspection Report",
        "property_overview": text[:300] if text else "Not Available",
        "areas_observed": [],
        "key_issues": ["See general notes — structured extraction failed"],
        "general_notes": text[:1000] if text else "Not Available",
        "data_gaps": ["Automatic JSON extraction failed — manual review needed"]
    }


def build_fallback_thermal_json(text: str) -> dict:
    return {
        "document_type": "Thermal Report",
        "property_overview": "Not Available",
        "scan_conditions": "Not Available",
        "areas_observed": [],
        "key_thermal_issues": ["See general notes — structured extraction failed"],
        "general_notes": text[:1000] if text else "Not Available",
        "data_gaps": ["Automatic JSON extraction failed — manual review needed"]
    }


def build_fallback_ddr() -> dict:
    return {
        "property_issue_summary": "Report generation encountered issues — see additional notes.",
        "area_wise_observations": [],
        "probable_root_causes": [],
        "severity_assessment": [],
        "recommended_actions": [],
        "additional_notes": ["DDR merge step failed — check intermediate JSON files in workspace."],
        "missing_or_unclear_info": ["Full analysis not available — LLM output could not be parsed."],
        "conflicts_found": []
    }


# ── Image map builder ─────────────────────────────────────────────────────────

def build_image_map(insp_data: dict, therm_data: dict) -> dict:
    """Build unified IMG_1...IMG_N map from both extracted documents."""
    image_map = {}
    all_images = insp_data.get("images", []) + therm_data.get("images", [])
    for i, img in enumerate(all_images):
        image_map[f"IMG_{i+1}"] = img
    return image_map


def build_image_summary(images: list, doc_prefix: str) -> str:
    """Build a human-readable image summary to inject into agent prompts."""
    if not images:
        return f"No images extracted from {doc_prefix} document."
    lines = [f"Found {len(images)} image(s) in {doc_prefix} document:"]
    for i, img in enumerate(images[:10]):
        lines.append(
            f"  IMG_{i+1}: page {img.get('page_num','?')}, "
            f"size {img.get('width','?')}x{img.get('height','?')}, "
            f"context: \"{img.get('nearby_text','')[:100]}\""
        )
    return "\n".join(lines)


# ── Main pipeline ─────────────────────────────────────────────────────────────

def run_pipeline(
    inspection_pdf: str,
    thermal_pdf: str,
    output_pdf: str,
    llm: str = "ollama/llama3.1",
    process_type: str = "sequential",
) -> str:

    print("\n" + "="*65)
    print("  DDR REPORT GENERATOR — CrewAI + Deterministic Pipeline")
    print("="*65)

    # ── Validate inputs ──────────────────────────────────────────────
    for path, label in [(inspection_pdf, "Inspection PDF"), (thermal_pdf, "Thermal PDF")]:
        if not os.path.exists(path):
            print(f"\n[ERROR] {label} not found: {path}")
            raise FileNotFoundError(f"{label} not found: {path}")

    # ── Workspace setup ──────────────────────────────────────────────
    workspace = Path(output_pdf).parent / "ddr_crewai_workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    print(f"\n[Config] LLM       : {llm}")
    print(f"[Config] Workspace : {workspace}")
    print(f"[Config] Output    : {output_pdf}")

    # ════════════════════════════════════════════════════════════════
    # STEP 1 — Extract both PDFs (deterministic Python, not LLM)
    # ════════════════════════════════════════════════════════════════
    print("\n" + "─"*65)
    print("  STEP 1/4 — Extracting PDFs (guaranteed Python execution)")
    print("─"*65)

    insp_data = extract_document(
        inspection_pdf,
        str(workspace / "images_inspection"),
        "inspection"
    )
    therm_data = extract_document(
        thermal_pdf,
        str(workspace / "images_thermal"),
        "thermal"
    )

    # Save raw extracted text for debugging
    (workspace / "raw_inspection_text.txt").write_text(
        insp_data["full_text"], encoding="utf-8"
    )
    (workspace / "raw_thermal_text.txt").write_text(
        therm_data["full_text"], encoding="utf-8"
    )
    print(f"  ✅ Inspection: {len(insp_data['pages'])} pages, {len(insp_data['images'])} images")
    print(f"  ✅ Thermal   : {len(therm_data['pages'])} pages, {len(therm_data['images'])} images")

    # Build image map and summaries
    image_map = build_image_map(insp_data, therm_data)
    insp_img_summary  = build_image_summary(insp_data["images"],  "inspection")
    therm_img_summary = build_image_summary(therm_data["images"], "thermal")

    # ════════════════════════════════════════════════════════════════
    # STEP 2 — Build agents and tasks
    # ════════════════════════════════════════════════════════════════
    print("\n" + "─"*65)
    print("  STEP 2/4 — Building CrewAI agents and tasks")
    print("─"*65)

    agents = build_agents(llm=llm)

    task_insp = build_task_inspection(
        agents["inspection_analyst"],
        insp_data["full_text"],
        insp_img_summary
    )
    task_therm = build_task_thermal(
        agents["thermal_specialist"],
        therm_data["full_text"],
        therm_img_summary
    )

    # Run Tasks 1 and 2 first to get their outputs for Task 3
    print("\n[Agent 1] Inspection Analyst analyzing report...")
    crew_phase1 = Crew(
        agents=[agents["inspection_analyst"], agents["thermal_specialist"]],
        tasks=[task_insp, task_therm],
        process=Process.sequential,
        verbose=True,
        memory=False,
    )
    result_phase1 = crew_phase1.kickoff()

    # Extract outputs from the two tasks
    task_insp_output  = str(task_insp.output.raw)  if task_insp.output  else ""
    task_therm_output = str(task_therm.output.raw) if task_therm.output else ""

    print(f"\n[Phase 1] Inspection agent output length : {len(task_insp_output)} chars")
    print(f"[Phase 1] Thermal agent output length    : {len(task_therm_output)} chars")

    # ════════════════════════════════════════════════════════════════
    # STEP 3 — Parse agent outputs → structured JSON (with fallbacks)
    # ════════════════════════════════════════════════════════════════
    print("\n" + "─"*65)
    print("  STEP 3/4 — Parsing agent outputs → structured JSON")
    print("─"*65)

    insp_json = extract_json_from_text(task_insp_output)
    if insp_json:
        print("  ✅ Inspection JSON parsed successfully")
    else:
        print("  ⚠️  Inspection JSON parse failed — using fallback")
        insp_json = build_fallback_inspection_json(insp_data["full_text"])

    therm_json = extract_json_from_text(task_therm_output)
    if therm_json:
        print("  ✅ Thermal JSON parsed successfully")
    else:
        print("  ⚠️  Thermal JSON parse failed — using fallback")
        therm_json = build_fallback_thermal_json(therm_data["full_text"])

    # Save intermediate JSONs
    insp_json_path  = workspace / "inspection_structured.json"
    therm_json_path = workspace / "thermal_structured.json"

    with open(insp_json_path, "w") as f:
        json.dump(insp_json, f, indent=2, ensure_ascii=False)
    with open(therm_json_path, "w") as f:
        json.dump(therm_json, f, indent=2, ensure_ascii=False)

    print(f"  ✅ Saved: {insp_json_path.name}")
    print(f"  ✅ Saved: {therm_json_path.name}")

    # ════════════════════════════════════════════════════════════════
    # STEP 4a — Diagnostic Lead merges both JSONs
    # ════════════════════════════════════════════════════════════════
    print("\n[Agent 3] Diagnostic Lead merging findings...")

    task_merge = build_task_merge(
        agents["diagnostic_lead"],
        json.dumps(insp_json, indent=2),
        json.dumps(therm_json, indent=2)
    )
    crew_merge = Crew(
        agents=[agents["diagnostic_lead"]],
        tasks=[task_merge],
        process=Process.sequential,
        verbose=True,
        memory=False,
    )
    crew_merge.kickoff()

    merge_output = str(task_merge.output.raw) if task_merge.output else ""
    ddr_json = extract_json_from_text(merge_output)
    if ddr_json:
        print("  ✅ Merged DDR JSON parsed successfully")
    else:
        print("  ⚠️  DDR merge parse failed — using fallback")
        ddr_json = build_fallback_ddr()

    # ════════════════════════════════════════════════════════════════
    # STEP 4b — Report Writer reviews and cleans the DDR JSON
    # ════════════════════════════════════════════════════════════════
    print("\n[Agent 4] Report Writer doing final quality check...")

    task_review = build_task_review(
        agents["report_writer"],
        json.dumps(ddr_json, indent=2)
    )
    crew_review = Crew(
        agents=[agents["report_writer"]],
        tasks=[task_review],
        process=Process.sequential,
        verbose=True,
        memory=False,
    )
    crew_review.kickoff()

    review_output = str(task_review.output.raw) if task_review.output else ""
    final_ddr = extract_json_from_text(review_output)
    if final_ddr:
        print("  ✅ Final DDR JSON reviewed and cleaned")
    else:
        print("  ⚠️  Review output unparseable — keeping merge output")
        final_ddr = ddr_json

    # Save final DDR JSON and image map
    ddr_json_path      = workspace / "ddr_merged.json"
    image_map_json_path = workspace / "image_map.json"

    with open(ddr_json_path, "w") as f:
        json.dump(final_ddr, f, indent=2, ensure_ascii=False)
    with open(image_map_json_path, "w") as f:
        json.dump(image_map, f, indent=2, ensure_ascii=False)

    print(f"  ✅ Saved: {ddr_json_path.name}")
    print(f"  ✅ Saved: {image_map_json_path.name}")

    # ════════════════════════════════════════════════════════════════
    # STEP 5 — Render PDF (deterministic Python, not LLM)
    # ════════════════════════════════════════════════════════════════
    print("\n" + "─"*65)
    print("  STEP 4/4 — Rendering DDR PDF (guaranteed Python execution)")
    print("─"*65)

    render_ddr_pdf(
        ddr=final_ddr,
        image_map=image_map,
        output_path=output_pdf,
        report_title="Detailed Diagnostic Report (DDR)"
    )

    # Save run summary
    summary = {
        "status": "complete",
        "output_pdf": str(Path(output_pdf).resolve()),
        "inspection_source": str(Path(inspection_pdf).resolve()),
        "thermal_source":    str(Path(thermal_pdf).resolve()),
        "llm_used": llm,
        "images_extracted": len(image_map),
        "inspection_areas":  len(insp_json.get("areas_observed", [])),
        "thermal_areas":     len(therm_json.get("areas_observed", [])),
        "ddr_areas":         len(final_ddr.get("area_wise_observations", [])),
        "sections_generated": [
            "Property Issue Summary", "Area-wise Observations",
            "Probable Root Causes", "Severity Assessment",
            "Recommended Actions", "Additional Notes",
            "Missing or Unclear Information"
        ]
    }
    with open(workspace / "run_summary.json", "w") as f:
        json.dump(summary, f, indent=2)

    # ── Final result ─────────────────────────────────────────────────
    print("\n" + "="*65)
    if os.path.exists(output_pdf):
        size_kb = os.path.getsize(output_pdf) // 1024
        print(f"  ✅  DDR REPORT COMPLETE")
        print(f"  PDF    : {output_pdf}  ({size_kb} KB)")
        print(f"  Images : {len(image_map)} extracted and indexed")
        print(f"  Areas  : {len(final_ddr.get('area_wise_observations', []))} in final report")
    else:
        print("  ❌  PDF not created — check error logs above")
    print(f"  Workspace: {workspace}/")
    print("="*65 + "\n")

    return output_pdf
