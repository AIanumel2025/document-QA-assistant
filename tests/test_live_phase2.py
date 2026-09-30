"""Paid/networked end-to-end test; explicitly opt in with RUN_LIVE_PHASE2_TEST=1."""

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv

from src.cli import main


pytestmark = pytest.mark.live_phase2


def test_live_acceptance_complete_path(monkeypatch, tmp_path):
    if os.getenv("RUN_LIVE_PHASE2_TEST") != "1":
        pytest.skip("set RUN_LIVE_PHASE2_TEST=1 to download BGE and call the configured OpenAI model")
    load_dotenv(".env", override=False)
    if not os.getenv("OPENAI_API_KEY"):
        pytest.fail("OPENAI_API_KEY is required for the opted-in live test")
    fitz = pytest.importorskip("fitz")
    source = tmp_path / "raw"
    source.mkdir()
    facts = [
        ("study-alpha.pdf", ["Population: 80 adults.", "Treatment improved recovery by 12 percent."]),
        ("study-beta.pdf", ["The trial enrolled 120 adults.", "Follow-up was complete.", "There was no significant difference in recovery."]),
        ("study-gamma.pdf", ["Background.", "Methods.", "Results.", "Follow-up was limited to six months."]),
    ]
    for filename, pages in facts:
        doc = fitz.open()
        for text in pages:
            page = doc.new_page(); page.insert_text((72, 72), text)
        doc.save(source / filename); doc.close()
    monkeypatch.setenv("APPROVED_SOURCE_DIR", str(source))
    monkeypatch.setenv("QDRANT_PATH", str(tmp_path / "qdrant"))
    assert main(["index"]) == 0
    # Three known, one unsupported, and the contrasting comparison are all exercised.
    assert main(["evaluate", "--cases", str(Path("docs/evaluation-fixtures.json"))]) == 0

