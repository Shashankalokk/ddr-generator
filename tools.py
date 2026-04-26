# tools.py
"""
tools.py — Custom CrewAI tools using @tool decorator.
"""

import os
import json
from pathlib import Path
from typing import Dict, Any
from crewai.tools import tool

from extractor import extract_document
from report_renderer import render_ddr_pdf


# ─────────────────────────────────────────────────────────────────────────────
# Tool 1 — PDF Extractor
# ─────────────────────────────────────────────────────────────────────────────

@tool("pdf_extractor")
def pdf_extractor_tool(pdf_path: str, doc_type: str, workspace_dir: str) -> str:
    """
    Extracts all text and images from a PDF document.
    Returns JSON string describing content and image metadata.
    """
    try:
        print(f"[TOOL] Extracting PDF: {pdf_path}")
        data = extract_document(pdf_path, workspace_dir, doc_type)
        result = {
            "status": "success",
            "source": data["source"],
            "prefix": data["prefix"],
            "page_count": len(data["pages"]),
            "full_text": data["full_text"],
            "image_count": len(data["images"]),
            "images": [
                {
                    "id": f"IMG_{i+1}",
                    "file": img["file"],
                    "page_num": img["page_num"],
                    "source_doc": img["source_doc"],
                    "nearby_text": img["nearby_text"][:200],
                    "dimensions": f"{img['width']}x{img['height']}"
                }
                for i, img in enumerate(data["images"])
            ]
        }
        json_str = json.dumps(result, ensure_ascii=False)
        print(f"[TOOL] PDF extracted successfully: {pdf_path}")
        return json_str
    except Exception as e:
        error_msg = f"Error extracting PDF: {str(e)}"
        print(f"[TOOL ERROR] {error_msg}")
        return json.dumps({"status": "error", "message": error_msg})


# ─────────────────────────────────────────────────────────────────────────────
# Tool 2 — JSON File Saver
# ─────────────────────────────────────────────────────────────────────────────

@tool("json_saver")
def json_saver_tool(filepath: str, content: str) -> str:
    """
    Saves a JSON string to a file on disk.
    """
    try:
        print(f"[TOOL] Saving JSON to: {filepath}")
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        parsed = json.loads(content)
        with open(filepath, "w") as f:
            json.dump(parsed, f, indent=2, ensure_ascii=False)
        print(f"[TOOL] Successfully saved JSON to: {filepath}")
        return f"Saved successfully to {filepath}"
    except json.JSONDecodeError as e:
        error_msg = f"Invalid JSON content: {e}"
        print(f"[TOOL ERROR] {error_msg}")
        return error_msg
    except Exception as e:
        error_msg = f"Failed to save file: {e}"
        print(f"[TOOL ERROR] {error_msg}")
        return error_msg


# ─────────────────────────────────────────────────────────────────────────────
# Tool 3 — JSON File Reader
# ─────────────────────────────────────────────────────────────────────────────

@tool("json_reader")
def json_reader_tool(filepath: str) -> str:
    """
    Reads a JSON file from disk and returns its content as a string.
    """
    try:
        print(f"[TOOL] Reading JSON from: {filepath}")
        with open(filepath, "r") as f:
            data = json.load(f)
        print(f"[TOOL] Successfully read JSON from: {filepath}")
        return json.dumps(data, ensure_ascii=False)
    except FileNotFoundError:
        error_msg = f"File not found: {filepath}"
        print(f"[TOOL ERROR] {error_msg}")
        return error_msg
    except Exception as e:
        error_msg = f"Error reading file: {e}"
        print(f"[TOOL ERROR] {error_msg}")
        return error_msg


# ─────────────────────────────────────────────────────────────────────────────
# Tool 4 — PDF Report Renderer
# ─────────────────────────────────────────────────────────────────────────────

@tool("pdf_renderer")
def pdf_renderer_tool(ddr_json_path: str, image_map_json_path: str, output_pdf_path: str) -> str:
    """
    Renders the final DDR PDF report from JSON files.
    """
    try:
        print(f"[RENDERER] Loading DDR JSON from: {ddr_json_path}")
        if not os.path.exists(ddr_json_path):
            return f"Error: DDR JSON not found at {ddr_json_path}"

        print(f"[RENDERER] Loading Image Map from: {image_map_json_path}")
        if not os.path.exists(image_map_json_path):
            return f"Error: Image map JSON not found at {image_map_json_path}"

        with open(ddr_json_path) as f:
            ddr = json.load(f)

        with open(image_map_json_path) as f:
            image_map = json.load(f)

        print(f"[RENDERER] Rendering PDF to: {output_pdf_path}")
        render_ddr_pdf(
            ddr=ddr,
            image_map=image_map,
            output_path=output_pdf_path,
            report_title="Detailed Diagnostic Report (DDR)"
        )

        if os.path.exists(output_pdf_path):
            print(f"[SUCCESS] PDF rendered → {output_pdf_path}")
            return f"PDF successfully rendered → {output_pdf_path}"
        else:
            print(f"[ERROR] PDF not created at {output_pdf_path}")
            return f"Error: PDF not created at {output_pdf_path}"

    except Exception as e:
        error_msg = f"Error rendering PDF: {e}"
        print(f"[RENDERER ERROR] {error_msg}")
        return error_msg
