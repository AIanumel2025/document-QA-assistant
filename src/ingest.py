"""PDF extraction with explicit provenance and diagnostics."""

from dataclasses import dataclass, field
import hashlib
from pathlib import Path
import re
from typing import Any

import fitz


@dataclass
class PageRecord:
    source_file: str
    source_identity: str
    document_version: str
    title: str
    page_number: int
    raw_text: str


@dataclass
class IngestionResult:
    path: Path
    pages: list[PageRecord] = field(default_factory=list)
    blank_pages: list[int] = field(default_factory=list)
    ocr_needed_pages: list[int] = field(default_factory=list)
    error: str | None = None

    @property
    def succeeded(self) -> bool:
        return self.error is None and bool(self.pages)

    def diagnostic(self) -> dict[str, Any]:
        return {
            "path": str(self.path),
            "succeeded": self.succeeded,
            "extracted_pages": len(self.pages),
            "blank_pages": self.blank_pages,
            "ocr_needed_pages": self.ocr_needed_pages,
            "error": self.error,
        }


def clean_text(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"(\w+)-\n(\w+)", r"\1\2", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def source_identity(pdf_path: Path, approved_dir: Path) -> str:
    """Return the normalized relative path, refusing paths outside the approved root."""
    root = approved_dir.resolve()
    relative = pdf_path.resolve().relative_to(root)
    return relative.as_posix()


def parse_pdf(pdf_path: Path, approved_dir: Path) -> IngestionResult:
    result = IngestionResult(path=pdf_path)
    try:
        identity = source_identity(pdf_path, approved_dir)
        version = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        with fitz.open(pdf_path) as document:
            metadata = document.metadata or {}
            title = metadata.get("title") or pdf_path.stem
            for index, page in enumerate(document):
                page_number = index + 1
                text = clean_text(page.get_text("text"))
                if text:
                    result.pages.append(PageRecord(
                        source_file=pdf_path.name,
                        source_identity=identity,
                        document_version=version,
                        title=title,
                        page_number=page_number,
                        raw_text=text,
                    ))
                elif page.get_images(full=True):
                    result.ocr_needed_pages.append(page_number)
                else:
                    result.blank_pages.append(page_number)
        if not result.pages:
            detail = "OCR required" if result.ocr_needed_pages else "all pages are blank"
            result.error = f"no extractable text ({detail})"
    except Exception as exc:
        result.error = f"PDF parsing failed: {exc}"
    return result


def discover_pdfs(approved_dir: Path) -> list[Path]:
    approved_dir.mkdir(parents=True, exist_ok=True)
    return sorted(path for path in approved_dir.rglob("*.pdf") if path.is_file())
