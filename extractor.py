"""
extractor.py
Extracts text and images from PDF documents (Inspection + Thermal reports).
"""

import fitz  # PyMuPDF
import pdfplumber
import os
import json
from pathlib import Path
from PIL import Image
import io


def extract_text_per_page(pdf_path: str) -> list[dict]:
    """Extract text from each page using pdfplumber."""
    pages_data = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            tables = page.extract_tables() or []
            table_text = ""
            for table in tables:
                for row in table:
                    if row:
                        table_text += " | ".join([str(c) if c else "" for c in row]) + "\n"
            pages_data.append({
                "page_num": i + 1,
                "text": text.strip(),
                "tables": table_text.strip()
            })
    return pages_data


def extract_images_from_pdf(pdf_path: str, output_dir: str, doc_prefix: str) -> list[dict]:
    """Extract all images from PDF using PyMuPDF, with page + position metadata."""
    os.makedirs(output_dir, exist_ok=True)
    images_metadata = []

    doc = fitz.open(pdf_path)
    for page_num in range(len(doc)):
        page = doc[page_num]
        image_list = page.get_images(full=True)

        for img_idx, img_info in enumerate(image_list):
            xref = img_info[0]
            try:
                base_image = doc.extract_image(xref)
                image_bytes = base_image["image"]
                image_ext = base_image["ext"]

                # Convert to PNG for consistency
                img = Image.open(io.BytesIO(image_bytes))
                if img.mode not in ("RGB", "RGBA"):
                    img = img.convert("RGB")

                # Skip tiny images (icons/logos < 50x50)
                if img.width < 50 or img.height < 50:
                    continue

                filename = f"{doc_prefix}_page{page_num + 1}_img{img_idx + 1}.png"
                filepath = os.path.join(output_dir, filename)
                img.save(filepath, "PNG")

                # Get nearby text as context clue
                nearby_text = _get_nearby_text(page, img_info)

                images_metadata.append({
                    "file": filepath,
                    "filename": filename,
                    "page_num": page_num + 1,
                    "img_index": img_idx + 1,
                    "width": img.width,
                    "height": img.height,
                    "nearby_text": nearby_text,
                    "source_doc": doc_prefix
                })
            except Exception as e:
                print(f"  Warning: Could not extract image xref={xref} on page {page_num+1}: {e}")

    doc.close()
    print(f"  Extracted {len(images_metadata)} images from {doc_prefix}")
    return images_metadata


def _get_nearby_text(page, img_info) -> str:
    """Get text near an image on the page for context."""
    try:
        # Get all text blocks on the page
        blocks = page.get_text("blocks")
        # Return first 300 chars of page text near image as context
        all_text = " ".join([b[4] for b in blocks if len(b) > 4])
        return all_text[:300].strip()
    except Exception:
        return ""


def build_full_text(pages_data: list[dict]) -> str:
    """Combine all page text into one string with page markers."""
    full = []
    for p in pages_data:
        full.append(f"\n--- Page {p['page_num']} ---\n{p['text']}")
        if p["tables"]:
            full.append(f"[TABLE DATA]\n{p['tables']}")
    return "\n".join(full)


def extract_document(pdf_path: str, output_dir: str, doc_prefix: str) -> dict:
    """Full extraction pipeline for one document."""
    print(f"\n[Extractor] Processing: {pdf_path}")
    pages = extract_text_per_page(pdf_path)
    full_text = build_full_text(pages)
    images = extract_images_from_pdf(pdf_path, output_dir, doc_prefix)
    print(f"  Extracted {len(pages)} pages of text")
    return {
        "source": pdf_path,
        "prefix": doc_prefix,
        "pages": pages,
        "full_text": full_text,
        "images": images
    }
