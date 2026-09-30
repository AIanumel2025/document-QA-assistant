"""SQLite persistence and orchestration for scoped conversations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Callable, Protocol

from .schemas import AnswerResult, ResultStatus


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class ConversationTurn:
    id: int
    conversation_id: str
    original_question: str
    resolved_question: str | None
    status: str
    answer: str | None
    citations: tuple[dict[str, Any], ...]
    reason: str | None
    created_at: str


@dataclass(frozen=True)
class Resolution:
    status: str
    resolved_question: str | None = None
    reason: str | None = None


class FollowUpResolver(Protocol):
    def resolve(self, question: str, history: tuple[ConversationTurn, ...]) -> Resolution: ...


class ConversationStore:
    """Owns a SQLite connection; callers must close it."""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path)
        try:
            self.connection.row_factory = sqlite3.Row
            self.connection.execute("PRAGMA foreign_keys = ON")
            self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS conversations (
              id TEXT PRIMARY KEY, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS turns (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              conversation_id TEXT NOT NULL REFERENCES conversations(id),
              original_question TEXT NOT NULL, resolved_question TEXT,
              status TEXT NOT NULL, answer TEXT, citations_json TEXT NOT NULL DEFAULT '[]',
              reason TEXT, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS unresolved_questions (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              conversation_id TEXT NOT NULL REFERENCES conversations(id),
              original_question TEXT NOT NULL, resolved_question TEXT NOT NULL,
              reason TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open',
              created_at TEXT NOT NULL, updated_at TEXT NOT NULL, resolved_at TEXT
            );
            CREATE UNIQUE INDEX IF NOT EXISTS one_open_unresolved
              ON unresolved_questions(conversation_id, original_question, resolved_question)
              WHERE status='open';
            CREATE TABLE IF NOT EXISTS unresolved_attempts (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              unresolved_id INTEGER NOT NULL REFERENCES unresolved_questions(id),
              status TEXT NOT NULL, reason TEXT, answer TEXT, created_at TEXT NOT NULL
            );
            """)
            self.connection.commit()
        except sqlite3.Error:
            self.connection.close()
            raise

    def close(self) -> None:
        self.connection.close()

    def _ensure_conversation(self, conversation_id: str) -> None:
        if not conversation_id or not conversation_id.strip():
            raise ValueError("conversation ID must not be empty")
        now = _now()
        self.connection.execute(
            "INSERT OR IGNORE INTO conversations(id, created_at, updated_at) VALUES (?, ?, ?)",
            (conversation_id, now, now),
        )

    def add_turn(self, conversation_id: str, original: str, resolved: str | None,
                 result: AnswerResult) -> int:
        self._ensure_conversation(conversation_id)
        citations = [vars(c) for group in result.citations for c in group]
        now = _now()
        cursor = self.connection.execute(
            """INSERT INTO turns(conversation_id, original_question, resolved_question,
               status, answer, citations_json, reason, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (conversation_id, original, resolved, result.status.value, result.answer,
             json.dumps(citations), result.reason or result.error, now),
        )
        self.connection.execute("UPDATE conversations SET updated_at=? WHERE id=?", (now, conversation_id))
        self.connection.commit()
        return int(cursor.lastrowid)

    def history(self, conversation_id: str, limit: int | None = None) -> tuple[ConversationTurn, ...]:
        if limit is not None and limit < 1:
            raise ValueError("history limit must be positive")
        suffix = "" if limit is None else " LIMIT ?"
        parameters = (conversation_id,) if limit is None else (conversation_id, limit)
        rows = self.connection.execute(
            "SELECT * FROM turns WHERE conversation_id=? ORDER BY id DESC" + suffix, parameters
        ).fetchall()
        turns = tuple(ConversationTurn(
            r["id"], r["conversation_id"], r["original_question"], r["resolved_question"],
            r["status"], r["answer"], tuple(json.loads(r["citations_json"])), r["reason"], r["created_at"]
        ) for r in rows)
        return tuple(reversed(turns))

    def list_conversations(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self.connection.execute(
            "SELECT id,created_at,updated_at FROM conversations ORDER BY updated_at DESC"
        ).fetchall()]

    def record_unresolved(self, conversation_id: str, original: str, resolved: str, reason: str) -> int:
        self._ensure_conversation(conversation_id)
        row = self.connection.execute(
            """SELECT id FROM unresolved_questions WHERE conversation_id=? AND original_question=?
               AND resolved_question=? AND status='open'""", (conversation_id, original, resolved)
        ).fetchone()
        if row:
            return int(row["id"])
        now = _now()
        cursor = self.connection.execute(
            """INSERT INTO unresolved_questions(conversation_id, original_question,
               resolved_question, reason, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)""",
            (conversation_id, original, resolved, reason, now, now),
        )
        unresolved_id = int(cursor.lastrowid)
        self.connection.execute(
            "INSERT INTO unresolved_attempts(unresolved_id,status,reason,created_at) VALUES (?, 'abstained', ?, ?)",
            (unresolved_id, reason, now),
        )
        self.connection.commit()
        return unresolved_id

    def list_unresolved(self, include_resolved: bool = False) -> list[dict[str, Any]]:
        where = "" if include_resolved else " WHERE status='open'"
        return [dict(row) for row in self.connection.execute(
            "SELECT * FROM unresolved_questions" + where + " ORDER BY id"
        ).fetchall()]

    def get_unresolved(self, unresolved_id: int) -> dict[str, Any]:
        row = self.connection.execute("SELECT * FROM unresolved_questions WHERE id=?", (unresolved_id,)).fetchone()
        if row is None:
            raise ValueError(f"unresolved question {unresolved_id} does not exist")
        return dict(row)

    def record_retry(self, unresolved_id: int, result: AnswerResult) -> None:
        item = self.get_unresolved(unresolved_id)
        now = _now()
        self.connection.execute(
            "INSERT INTO unresolved_attempts(unresolved_id,status,reason,answer,created_at) VALUES (?, ?, ?, ?, ?)",
            (unresolved_id, result.status.value, result.reason or result.error, result.answer, now),
        )
        if result.status is ResultStatus.ANSWERED:
            self.connection.execute(
                "UPDATE unresolved_questions SET status='resolved',updated_at=?,resolved_at=? WHERE id=?",
                (now, now, unresolved_id),
            )
        elif result.status is ResultStatus.ABSTAINED:
            self.connection.execute(
                "UPDATE unresolved_questions SET reason=?,updated_at=? WHERE id=?",
                (result.reason, now, unresolved_id),
            )
        # An operational error is an attempt, but cannot alter/erase the prior open state.
        self.connection.commit()

    def attempts(self, unresolved_id: int) -> list[dict[str, Any]]:
        return [dict(r) for r in self.connection.execute(
            "SELECT * FROM unresolved_attempts WHERE unresolved_id=? ORDER BY id", (unresolved_id,)
        ).fetchall()]


class ConversationService:
    def __init__(self, store: ConversationStore, resolver: FollowUpResolver,
                 ask: Callable[[str], AnswerResult]):
        self.store, self.resolver, self.ask_grounded = store, resolver, ask

    def ask(self, conversation_id: str, question: str) -> AnswerResult:
        try:
            resolution = self.resolver.resolve(question, self.store.history(conversation_id))
        except (RuntimeError, ValueError) as exc:
            # Resolver failures are operational errors, never research abstentions.
            result = AnswerResult(ResultStatus.ERROR, error=str(exc))
            self.store.add_turn(conversation_id, question, None, result)
            return result
        if resolution.status == "clarification_required":
            result = AnswerResult(ResultStatus.CLARIFICATION_REQUIRED, reason=resolution.reason or "ambiguous_reference")
            self.store.add_turn(conversation_id, question, None, result)
            return result
        if resolution.status != "resolved" or not resolution.resolved_question:
            result = AnswerResult(ResultStatus.ERROR, error="follow-up resolver returned invalid output")
            self.store.add_turn(conversation_id, question, None, result)
            return result
        result = self.ask_grounded(resolution.resolved_question)
        self.store.add_turn(conversation_id, question, resolution.resolved_question, result)
        if result.status is ResultStatus.ABSTAINED:
            self.store.record_unresolved(conversation_id, question, resolution.resolved_question,
                                         result.reason or "insufficient_evidence")
        return result

    def retry(self, unresolved_id: int) -> AnswerResult:
        item = self.store.get_unresolved(unresolved_id)
        if item["status"] != "open":
            return AnswerResult(ResultStatus.ERROR, error="unresolved question is already resolved")
        result = self.ask_grounded(item["resolved_question"])
        self.store.record_retry(unresolved_id, result)
        if result.status is ResultStatus.ANSWERED:
            self.store.add_turn(item["conversation_id"], item["original_question"],
                                item["resolved_question"], result)
        return result
