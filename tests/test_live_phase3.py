"""Paid/networked Phase 3 acceptance; opt in with RUN_LIVE_PHASE3_TEST=1."""
import os
import pytest
from dotenv import load_dotenv
from src.cli import main
pytestmark = pytest.mark.live_phase3

def test_live_conversation_followup_and_unresolved(monkeypatch, tmp_path):
    if os.getenv("RUN_LIVE_PHASE3_TEST") != "1": pytest.skip("set RUN_LIVE_PHASE3_TEST=1 to download BGE and call OpenAI")
    load_dotenv(".env", override=False)
    if not os.getenv("OPENAI_API_KEY"): pytest.fail("OPENAI_API_KEY is required for the opted-in live test")
    fitz = pytest.importorskip("fitz"); source = tmp_path / "raw"; source.mkdir(); doc = fitz.open()
    page = doc.new_page(); page.insert_text((72, 72), "The Harbor Study found a 12 percent recovery improvement.")
    page = doc.new_page(); page.insert_text((72, 72), "The Harbor Study enrolled 80 adults from Bristol.")
    doc.save(source / "harbor.pdf"); doc.close()
    monkeypatch.setenv("APPROVED_SOURCE_DIR", str(source)); monkeypatch.setenv("QDRANT_PATH", str(tmp_path / "qdrant")); monkeypatch.setenv("CONVERSATION_DB_PATH", str(tmp_path / "conversations.sqlite3"))
    assert main(["index"]) == 0
    assert main(["ask", "What did the Harbor Study find?", "--conversation-id", "acceptance"]) == 0
    assert main(["ask", "Who participated in that study?", "--conversation-id", "acceptance"]) == 0
    assert main(["ask", "What was its ten-year mortality?", "--conversation-id", "acceptance", "--json"]) == 1
    assert main(["unresolved-list", "--json"]) == 0
