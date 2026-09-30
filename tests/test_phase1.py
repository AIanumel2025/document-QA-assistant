from dataclasses import replace
import base64
import hashlib
from pathlib import Path

import fitz
import numpy as np
import pytest

from src.config import Settings
from src.embed import QUERY_INSTRUCTION, chunk_page
from src.index import PersistentIndex
from src.ingest import PageRecord, parse_pdf
from src.retrieve import PolicyRetriever


class FakeTokenizer:
    model_max_length = 32

    def encode(self, text, add_special_tokens=True, truncation=False):
        ids = [int(hashlib.sha256(word.encode()).hexdigest()[:8], 16) for word in text.split()]
        return ([1] + ids + [2]) if add_special_tokens else ids

    def decode(self, ids, skip_special_tokens=True):
        # Chunking only requires stable, non-empty decoded content in these tests.
        return " ".join(f"token-{value}" for value in ids)

    def num_special_tokens_to_add(self, pair=False):
        return 2


class FakeEmbedder:
    model_name = "fake-test-embeddings"
    dimension = 8
    tokenizer = FakeTokenizer()

    def _encode(self, text):
        vector = np.zeros(self.dimension, dtype=float)
        for word in text.lower().split():
            vector[int(hashlib.sha256(word.encode()).hexdigest(), 16) % self.dimension] += 1
        norm = np.linalg.norm(vector)
        return vector / norm if norm else vector

    def encode_documents(self, texts):
        return np.array([self._encode(text) for text in texts])

    def encode_query(self, query):
        return self._encode(query)


def write_pdf(path: Path, pages: list[str], title="Synthetic Study"):
    document = fitz.open()
    document.set_metadata({"title": title})
    for text in pages:
        page = document.new_page()
        if text:
            page.insert_text((72, 72), text)
    document.save(path)
    document.close()


@pytest.fixture
def settings(tmp_path):
    source = tmp_path / "approved"
    source.mkdir()
    return Settings(source, tmp_path / "qdrant", "test_docs", "fake-test-embeddings", 24, 4)


def test_pdf_provenance_and_meaningful_short_text(settings):
    pdf = settings.source_dir / "nested" / "study.pdf"
    pdf.parent.mkdir()
    write_pdf(pdf, ["Short fact.", "", "Second page evidence."])
    result = parse_pdf(pdf, settings.source_dir)
    assert result.succeeded
    assert [(p.source_file, p.source_identity, p.page_number, p.raw_text) for p in result.pages] == [
        ("study.pdf", "nested/study.pdf", 1, "Short fact."),
        ("study.pdf", "nested/study.pdf", 3, "Second page evidence."),
    ]
    assert result.blank_pages == [2]
    assert len(result.pages[0].document_version) == 64


def test_chunks_fit_budget_and_location_ids_are_distinct():
    tokenizer = FakeTokenizer()
    common = dict(document_version="a" * 64, title="A title", page_number=1, raw_text="same words " * 50)
    page_a = PageRecord(source_file="a.pdf", source_identity="a.pdf", **common)
    page_b = PageRecord(source_file="b.pdf", source_identity="b.pdf", **common)
    chunks = chunk_page(page_a, tokenizer, 20, 3)
    assert len(chunks) > 1
    assert all(len(tokenizer.encode(c.embedding_input)) <= 20 for c in chunks)
    assert all(QUERY_INSTRUCTION not in c.embedding_input for c in chunks)
    assert chunks[0].point_id != chunk_page(page_b, tokenizer, 20, 3)[0].point_id
    with pytest.raises(ValueError):
        chunk_page(page_a, tokenizer, 10, 10)


def test_idempotence_changed_replacement_and_reopen_retrieval(settings):
    pdf = settings.source_dir / "facts.pdf"
    write_pdf(pdf, ["The cobalt result is forty two."])
    first = PersistentIndex(settings, FakeEmbedder())
    assert first.index_directory().failures == []
    initial_count = first.point_count()
    assert initial_count > 0
    assert first.index_directory().failures == []
    assert first.point_count() == initial_count
    first.close()

    reopened = PolicyRetriever(settings, FakeEmbedder())
    hits = reopened.search("cobalt forty two", top_k=1)
    assert hits[0]["source_file"] == "facts.pdf"
    assert hits[0]["page_number"] == 1
    assert hits[0]["id"]
    assert isinstance(hits[0]["score"], float)
    old_version = hits[0]["document_version"]
    reopened.close()

    write_pdf(pdf, ["The replacement result concerns amber only.", "A second replacement page."])
    updated = PersistentIndex(settings, FakeEmbedder())
    report = updated.index_directory()
    assert report.failures == []
    records, _ = updated.client.scroll(settings.collection_name, limit=100, with_payload=True)
    assert records
    assert all(record.payload["document_version"] != old_version for record in records)
    assert {record.payload["page_number"] for record in records} == {1, 2}
    updated.close()


def test_unreadable_and_no_text_are_explicit_failures(settings):
    corrupt = settings.source_dir / "broken.pdf"
    corrupt.write_bytes(b"not a PDF")
    blank = settings.source_dir / "blank.pdf"
    write_pdf(blank, [""])
    image_only = settings.source_dir / "scan.pdf"
    document = fitz.open()
    page = document.new_page()
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    page.insert_image(fitz.Rect(72, 72, 100, 100), stream=png)
    document.save(image_only)
    document.close()
    assert "PDF parsing failed" in parse_pdf(corrupt, settings.source_dir).error
    assert "no extractable text" in parse_pdf(blank, settings.source_dir).error
    scan_result = parse_pdf(image_only, settings.source_dir)
    assert scan_result.ocr_needed_pages == [1]
    assert "OCR required" in scan_result.error
    index = PersistentIndex(settings, FakeEmbedder())
    report = index.index_directory()
    index.close()
    assert report.files_indexed == 0
    assert len(report.failures) == 3


def test_mixed_readable_and_scanned_pages_are_visible(settings):
    mixed = settings.source_dir / "mixed.pdf"
    document = fitz.open()
    readable = document.new_page()
    readable.insert_text((72, 72), "Readable short evidence.")
    scanned = document.new_page()
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    scanned.insert_image(fitz.Rect(72, 72, 100, 100), stream=png)
    document.save(mixed)
    document.close()

    result = parse_pdf(mixed, settings.source_dir)
    assert result.succeeded
    assert [page.page_number for page in result.pages] == [1]
    assert result.ocr_needed_pages == [2]
    assert result.diagnostic()["ocr_needed_pages"] == [2]


def test_rejects_source_outside_approved_directory(settings, tmp_path):
    outside = tmp_path / "outside.pdf"
    write_pdf(outside, ["text"])
    result = parse_pdf(outside, settings.source_dir)
    assert not result.succeeded
    assert "PDF parsing failed" in result.error


def test_incompatible_manifest_is_clear(settings):
    index = PersistentIndex(settings, FakeEmbedder())
    index.close()
    incompatible = replace(settings, chunk_size=settings.chunk_size + 1)
    with pytest.raises(RuntimeError, match="incompatible"):
        PersistentIndex(incompatible, FakeEmbedder())


class ExpandingTokenizer:
    model_max_length = 32

    def encode(self, text, add_special_tokens=True, truncation=False):
        if text.startswith("Document:"):
            prefix, body = text.split("\n", 1)
            ids = [100, 101] + [0] * len(body.split())
        else:
            ids = [int(word) for word in text.split()]
        return [200] + ids + [201] if add_special_tokens else ids

    def decode(self, ids, skip_special_tokens=True):
        return " ".join(f"{value} piece extra" for value in ids)

    def num_special_tokens_to_add(self, pair=False):
        return 2


@pytest.mark.parametrize("overlap", [0, 3, 10])
def test_retokenization_expansion_fits_without_losing_page_tokens(overlap):
    tokenizer = ExpandingTokenizer()
    page = PageRecord(source_file="paper.pdf", source_identity="drive:paper",
                      document_version="b" * 64, title="Research", page_number=7,
                      raw_text=" ".join(str(i) for i in range(40)))
    chunks = chunk_page(page, tokenizer, 16, overlap)
    assert len(chunks) > 1
    assert all(len(tokenizer.encode(c.embedding_input)) <= 16 for c in chunks)
    covered = {int(word) for c in chunks for word in c.text.split() if word.isdigit()}
    assert covered == set(range(40))
    assert all(c.payload["page_number"] == 7 for c in chunks)
    assert [c.point_id for c in chunks] == [
        c.point_id for c in chunk_page(page, tokenizer, 16, overlap)
    ]
