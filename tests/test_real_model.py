"""Opt-in real BGE + persistent Qdrant smoke test."""

import os

import fitz
import pytest

from src.config import Settings
from src.index import PersistentIndex
from src.retrieve import PolicyRetriever


pytestmark = pytest.mark.real_model


@pytest.mark.skipif(os.getenv("RUN_REAL_MODEL_TEST") != "1", reason="set RUN_REAL_MODEL_TEST=1 to download/run BGE")
def test_real_bge_persists_and_retrieves_expected_page(tmp_path):
    source = tmp_path / "raw"
    source.mkdir()
    pdf = source / "known-fact.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "The Zephyr trial reported a remission rate of 73 percent.")
    document.save(pdf)
    document.close()
    settings = Settings(source, tmp_path / "qdrant", "smoke", "BAAI/bge-base-en-v1.5", 384, 48)

    index = PersistentIndex(settings)
    report = index.index_directory()
    assert report.failures == []
    index.close()

    retriever = PolicyRetriever(settings)
    result = retriever.search("What remission rate did the Zephyr trial report?", top_k=1)[0]
    retriever.close()
    assert result["source_file"] == "known-fact.pdf"
    assert result["page_number"] == 1

