from dataclasses import replace

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from src.api import Runtime, create_app
from src.config import Settings
from src.conversation import ConversationStore
from src.schemas import AnswerResult, ResultStatus


class Retriever:
    def __init__(self): self.closed = False
    def search(self, question, top_k=5): return []
    def close(self): self.closed = True


class Model:
    def _call(self, system, user): return {"status":"clarification_required","reason":"ambiguous_reference"}


def settings(tmp_path):
    return Settings(tmp_path/"raw", tmp_path/"qdrant", "c", "fake", 32, 4,
                    conversation_db_path=tmp_path/"history.db", api_bearer_token="strong-secret",
                    api_max_question_chars=20, api_max_top_k=5)


def test_auth_workflows_structured_results_cleanup_and_no_folder_bypass(tmp_path):
    configured=settings(tmp_path); holder={}
    def factory(s):
        rt=Runtime(s, Retriever(), Model(), ConversationStore(s.conversation_db_path)); holder["rt"]=rt; return rt
    with TestClient(create_app(configured, factory)) as client:
        protected=[("get","/api/conversations"),("get","/api/unresolved"),("post","/api/questions")]
        for method,path in protected:
            response=getattr(client,method)(path)
            assert response.status_code == 401 and "strong-secret" not in response.text
            response=getattr(client,method)(path,headers={"Authorization":"Bearer wrong"})
            assert response.status_code == 401
        headers={"Authorization":"Bearer strong-secret"}
        created=client.post("/api/conversations",headers=headers).json()["conversation_id"]
        abstained=client.post("/api/questions",headers=headers,json={"question":"unknown?","conversation_id":created})
        assert abstained.json()["status"] == "abstained"
        history=client.get(f"/api/conversations/{created}",headers=headers).json()["turns"]
        assert history[0]["status"] == "abstained"
        assert client.get("/api/unresolved",headers=headers).json()["unresolved"]
        assert client.post("/api/ingestion/drive",headers=headers,json={"folder_id":"attacker","path":"/tmp"}).status_code == 503
        assert client.post("/api/questions",headers=headers,json={"question":"x"*21}).status_code == 422
    assert holder["rt"].retriever.closed


def test_answer_error_and_clarification_shapes(tmp_path):
    configured=settings(tmp_path); headers={"Authorization":"Bearer strong-secret"}
    class CustomRuntime(Runtime):
        def pipeline(self, top_k):
            class P:
                def ask(_, question):
                    if question == "answer": return AnswerResult(ResultStatus.ANSWERED, answer="safe")
                    return AnswerResult(ResultStatus.ERROR, error="provider unavailable")
            return P()
    with TestClient(create_app(configured, lambda s: CustomRuntime(s, Retriever(), Model(), ConversationStore(s.conversation_db_path)))) as client:
        assert client.post("/api/questions",headers=headers,json={"question":"answer"}).json() == {"status":"answered","answer":"safe"}
        assert client.post("/api/questions",headers=headers,json={"question":"failure"}).json()["status"] == "error"
        cid=client.post("/api/conversations",headers=headers).json()["conversation_id"]
        client.post("/api/questions",headers=headers,json={"question":"first","conversation_id":cid})
        result=client.post("/api/questions",headers=headers,json={"question":"what about it?","conversation_id":cid}).json()
        assert result == {"status":"clarification_required","reason":"ambiguous_reference"}


def test_interface_uses_text_content_and_no_persistent_browser_storage(tmp_path):
    with TestClient(create_app(settings(tmp_path), lambda s: Runtime(s, Retriever(), Model(), ConversationStore(s.conversation_db_path)))) as client:
        html=client.get("/").text
    assert "textContent" in html
    assert "innerHTML" not in html and "localStorage" not in html and "sessionStorage" not in html
