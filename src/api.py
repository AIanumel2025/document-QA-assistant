"""Authenticated single-owner HTTP API and compact browser interface."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import asdict
import hmac
from pathlib import Path
from typing import Any, Callable
import uuid

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .config import Settings, get_settings
from .conversation import ConversationService, ConversationStore
from .drive import DriveIngestor, GoogleDriveAdapter
from .generate import OpenAIModelAdapter
from .pipeline import AnswerPipeline
from .resolve import OpenAIFollowUpResolver
from .retrieve import PolicyRetriever
from .schemas import AnswerResult, ResultStatus


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1)
    conversation_id: str | None = Field(default=None, min_length=1, max_length=128,
                                         pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    top_k: int = Field(default=5, ge=1)


class Runtime:
    """Own all local resources. One runtime means one Qdrant client and SQLite connection."""

    def __init__(self, settings: Settings, retriever: PolicyRetriever | None = None,
                 model: Any | None = None, store: ConversationStore | None = None,
                 drive_ingestor: DriveIngestor | None = None):
        self.settings = settings
        self.retriever = retriever or PolicyRetriever(settings)
        self.model = model or OpenAIModelAdapter(settings.openai_api_key, settings.llm_model,
                                                 settings.llm_timeout, settings.llm_max_output_tokens)
        self.store = store or ConversationStore(settings.conversation_db_path)
        self.drive_ingestor = drive_ingestor
        self.lock = asyncio.Lock()

    def pipeline(self, top_k: int) -> AnswerPipeline:
        return AnswerPipeline(self.retriever, self.model, top_k)

    def conversations(self, top_k: int) -> ConversationService:
        return ConversationService(
            self.store, OpenAIFollowUpResolver(self.model, self.settings.api_max_history_turns),
            self.pipeline(top_k).ask,
        )

    def close(self) -> None:
        try:
            self.store.close()
        finally:
            self.retriever.close()


def result_response(result: AnswerResult) -> dict[str, Any]:
    return result.to_dict()


def create_app(settings: Settings | None = None, runtime_factory: Callable[[Settings], Runtime] | None = None) -> FastAPI:
    configured = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if not configured.api_bearer_token:
            raise RuntimeError("API_BEARER_TOKEN must be configured before starting the API")
        app.state.runtime = runtime_factory(configured) if runtime_factory else Runtime(configured)
        try:
            yield
        finally:
            app.state.runtime.close()

    app = FastAPI(title="Document QA Assistant", version="4.0", lifespan=lifespan)

    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, exc: HTTPException) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) else "request failed"
        return JSONResponse({"status": "error", "error": message}, status_code=exc.status_code,
                            headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, _exc: RequestValidationError) -> JSONResponse:
        return JSONResponse({"status": "error", "error": "request validation failed"}, status_code=422)

    @app.exception_handler(Exception)
    async def internal_error(_request: Request, _exc: Exception) -> JSONResponse:
        return JSONResponse({"status": "error", "error": "internal server error"}, status_code=500)

    def authenticate(authorization: str | None = Header(default=None)) -> None:
        expected = configured.api_bearer_token
        supplied = authorization[7:] if authorization and authorization.startswith("Bearer ") else ""
        if not expected or not supplied or not hmac.compare_digest(supplied, expected):
            raise HTTPException(status_code=401, detail="invalid or missing bearer credential",
                                headers={"WWW-Authenticate": "Bearer"})

    def runtime(request: Request) -> Runtime:
        return request.app.state.runtime

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/questions", dependencies=[Depends(authenticate)])
    async def ask(body: AskRequest, rt: Runtime = Depends(runtime)) -> dict[str, Any]:
        question = body.question.strip()
        if not question:
            raise HTTPException(422, "question must not be blank")
        if len(question) > configured.api_max_question_chars:
            raise HTTPException(422, f"question exceeds {configured.api_max_question_chars} characters")
        if body.top_k > configured.api_max_top_k:
            raise HTTPException(422, f"top_k exceeds {configured.api_max_top_k}")
        async with rt.lock:
            result = (rt.conversations(body.top_k).ask(body.conversation_id, question)
                      if body.conversation_id else rt.pipeline(body.top_k).ask(question))
        return result_response(result)

    @app.get("/api/conversations", dependencies=[Depends(authenticate)])
    async def conversations(rt: Runtime = Depends(runtime)) -> dict[str, Any]:
        async with rt.lock:
            return {"conversations": rt.store.list_conversations()}

    @app.post("/api/conversations", dependencies=[Depends(authenticate)])
    async def new_conversation(rt: Runtime = Depends(runtime)) -> dict[str, str]:
        conversation_id = str(uuid.uuid4())
        async with rt.lock:
            rt.store._ensure_conversation(conversation_id)
            rt.store.connection.commit()
        return {"conversation_id": conversation_id}

    @app.get("/api/conversations/{conversation_id}", dependencies=[Depends(authenticate)])
    async def history(conversation_id: str, rt: Runtime = Depends(runtime)) -> dict[str, Any]:
        async with rt.lock:
            turns = rt.store.history(conversation_id, configured.api_max_history_turns)
        return {"conversation_id": conversation_id, "turns": [asdict(turn) for turn in turns]}

    @app.get("/api/unresolved", dependencies=[Depends(authenticate)])
    async def unresolved(include_resolved: bool = Query(False), rt: Runtime = Depends(runtime)) -> dict[str, Any]:
        async with rt.lock:
            return {"unresolved": rt.store.list_unresolved(include_resolved)}

    @app.post("/api/unresolved/{unresolved_id}/retry", dependencies=[Depends(authenticate)])
    async def retry(unresolved_id: int, rt: Runtime = Depends(runtime)) -> dict[str, Any]:
        try:
            async with rt.lock:
                result = rt.conversations(5).retry(unresolved_id)
            return result_response(result)
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from None

    @app.post("/api/ingestion/drive", dependencies=[Depends(authenticate)])
    async def ingest(rt: Runtime = Depends(runtime)) -> dict[str, Any]:
        try:
            async with rt.lock:
                ingestor = rt.drive_ingestor
                if ingestor is None:
                    if not configured.drive_folder_id or not configured.drive_credentials_file:
                        raise RuntimeError("approved Drive ingestion is not configured")
                    ingestor = DriveIngestor(GoogleDriveAdapter(configured.drive_credentials_file),
                                             configured.drive_folder_id, configured.drive_ingestion_dir,
                                             configured.drive_max_file_bytes)
                report = ingestor.sync()
                indexed = rt.retriever.index.index_directory(configured.drive_ingestion_dir)
                report.indexed, report.points_written = indexed.files_indexed, indexed.points_written
                report.failures.extend({"file": Path(f["file"]).name, "error": f["error"]}
                                       for f in indexed.failures)
            return report.to_dict()
        except (OSError, RuntimeError, ValueError) as exc:
            raise HTTPException(503, f"Drive ingestion failed: {type(exc).__name__}") from None

    @app.get("/", response_class=HTMLResponse)
    async def interface() -> HTMLResponse:
        return HTMLResponse((Path(__file__).with_name("static") / "index.html").read_text(encoding="utf-8"))

    return app


app = create_app()
