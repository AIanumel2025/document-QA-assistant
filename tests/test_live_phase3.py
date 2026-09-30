"""Paid/networked Phase 3 acceptance; opt in with RUN_LIVE_PHASE3_TEST=1."""
import json
import os

import pytest
from dotenv import load_dotenv

from src.cli import main
from src.conversation import ConversationStore

pytestmark = pytest.mark.live_phase3


def test_live_conversation_followup_and_unresolved(monkeypatch, tmp_path, capsys):
    if os.getenv("RUN_LIVE_PHASE3_TEST") != "1":
        pytest.skip("set RUN_LIVE_PHASE3_TEST=1 to download BGE and call OpenAI")
    load_dotenv(".env", override=False)
    if not os.getenv("OPENAI_API_KEY"):
        pytest.fail("OPENAI_API_KEY is required for the opted-in live test")
    fitz = pytest.importorskip("fitz")
    source = tmp_path / "raw"
    source.mkdir()
    with fitz.open() as doc:
        page = doc.new_page()
        page.insert_text((72, 72), "The Harbor Study found a 12 percent recovery improvement.")
        page = doc.new_page()
        page.insert_text((72, 72), "The Harbor Study enrolled 80 adults from Bristol.")
        doc.save(source / "harbor.pdf")
    db_path = tmp_path / "conversations.sqlite3"
    monkeypatch.setenv("APPROVED_SOURCE_DIR", str(source))
    monkeypatch.setenv("QDRANT_PATH", str(tmp_path / "qdrant"))
    monkeypatch.setenv("CONVERSATION_DB_PATH", str(db_path))
    assert main(["index"]) == 0
    assert not json.loads(capsys.readouterr().out)["failures"]

    def ask(question, expected_exit):
        code = main(["ask", question, "--conversation-id", "acceptance", "--json"])
        result = json.loads(capsys.readouterr().out)
        assert code == expected_exit, result
        return result

    outcome = ask("What did the Harbor Study find?", 0)
    followup = ask("Who participated in that study?", 0)
    unsupported = ask("What was its ten-year mortality?", 1)
    assert outcome["status"] == followup["status"] == "answered"
    assert "12 percent" in outcome["answer"].casefold() or "12%" in outcome["answer"]
    assert "80 adults" in followup["answer"].casefold()
    assert "bristol" in followup["answer"].casefold()
    for result, page_number in ((outcome, 1), (followup, 2)):
        citations = [citation for claim in result["claims"] for citation in claim["citations"]]
        assert any(c["source_file"] == "harbor.pdf" and c["page_number"] == page_number
                   and c["document_version"] for c in citations), result
    assert unsupported["status"] == "abstained" and unsupported["reason"]

    # Each CLI call has closed its connection; reopen to verify durable state.
    store = ConversationStore(db_path)
    try:
        turns = store.history("acceptance")
        assert len(turns) == 3
        assert [turn.status for turn in turns] == ["answered", "answered", "abstained"]
        assert "harbor" in turns[1].resolved_question.casefold()
        assert [turn.answer for turn in turns] == [outcome["answer"], followup["answer"], unsupported["answer"]]
        assert all(turn.citations for turn in turns[:2])
        assert store.history("other-conversation") == ()
        records = store.list_unresolved()
        assert len(records) == 1
        record = records[0]
        assert record["conversation_id"] == "acceptance" and record["status"] == "open"
        assert record["original_question"] == "What was its ten-year mortality?"
        assert record["resolved_question"] == turns[2].resolved_question
        assert record["reason"] == unsupported["reason"]
        assert [a["status"] for a in store.attempts(record["id"])] == ["abstained"]
    finally:
        store.close()
    assert main(["unresolved-list", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == records
    print(json.dumps({"outcome": outcome, "followup": followup,
                      "unsupported": unsupported, "persisted_unresolved": records,
                      "persistence_checks": "PASS"}, indent=2))
