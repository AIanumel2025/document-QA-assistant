import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List

import fitz  # PyMuPDF

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

RAW_DIR = Path("data/raw")
PARSED_DIR = Path("data/chunks")

def clean_text(text: str) -> str:
    """Basic text normalization to remove OCR artifacts and excessive whitespace."""
    if not text:
        return ""
    # Fix hyphenated words broken across lines
    text = re.sub(r'(\w+)-\n(\w+)', r'\1\2', text)
    # Condense excessive newlines
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

def parse_pdf(pdf_path: Path) -> List[Dict[str, Any]]:
    """Extracts text page-by-page from a PDF, capturing metadata for provenance."""
    log.info(f"Parsing {pdf_path.name}...")
    doc = fitz.open(pdf_path)
    meta = doc.metadata
    
    # Fallbacks for metadata if the PDF doesn't have strict properties set
    title = meta.get("title") if meta.get("title") else pdf_path.stem
    issuing_body = meta.get("author") if meta.get("author") else "Unknown"

    pages_data = []
    for page_num, page in enumerate(doc):
        text = clean_text(page.get_text("text"))
        if not text or len(text) < 50:  # Skip blank pages or pages with just page numbers
            continue

        pages_data.append({
            "source_file": pdf_path.name,
            "title": title,
            "issuing_body": issuing_body,
            "page_number": page_num + 1,
            "raw_text": text
        })

    doc.close()
    return pages_data

def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PARSED_DIR.mkdir(parents=True, exist_ok=True)

    pdf_files = list(RAW_DIR.glob("*.pdf"))
    if not pdf_files:
        log.warning(f"No PDFs found in {RAW_DIR}. Drop some files there and run again.")
        return

    all_pages = []
    for pdf_path in pdf_files:
        try:
            pages = parse_pdf(pdf_path)
            all_pages.extend(pages)
        except Exception as e:
            log.error(f"Failed to parse {pdf_path.name}: {e}")

    # Save to a single intermediate JSONL file for the embedder
    output_file = PARSED_DIR / "parsed_pages.jsonl"
    with open(output_file, "w", encoding="utf-8") as f:
        for page in all_pages:
            f.write(json.dumps(page, ensure_ascii=False) + "\n")
            
    log.info(f"Successfully extracted {len(all_pages)} pages. Saved to {output_file}")

if __name__ == "__main__":
    main()
