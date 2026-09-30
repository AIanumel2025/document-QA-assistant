"""Typed values passed between retrieval, models, policy, and presentation."""

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any


class ResultStatus(str, Enum):
    ANSWERED = "answered"
    ABSTAINED = "abstained"
    ERROR = "error"
    CLARIFICATION_REQUIRED = "clarification_required"


class SupportStatus(str, Enum):
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"
    UNCERTAIN = "uncertain"


@dataclass(frozen=True)
class Evidence:
    reference: str
    id: str
    score: float
    text: str
    source_file: str
    page_number: int
    source_identity: str
    document_version: str

    @classmethod
    def from_hit(cls, hit: dict[str, Any], reference: str) -> "Evidence":
        required = ("id", "score", "text", "source_file", "page_number", "source_identity", "document_version")
        missing = [key for key in required if hit.get(key) is None or hit.get(key) == ""]
        if missing:
            raise ValueError(f"retrieved evidence is missing metadata: {', '.join(missing)}")
        page = hit["page_number"]
        if isinstance(page, bool) or not isinstance(page, int) or page < 1:
            raise ValueError("retrieved evidence has an invalid physical PDF page")
        for key in ("id", "text", "source_file", "source_identity", "document_version"):
            if not isinstance(hit[key], str) or not hit[key].strip():
                raise ValueError(f"retrieved evidence has invalid {key}")
        score = hit["score"]
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score):
            raise ValueError("retrieved evidence has an invalid score")
        return cls(reference, hit["id"], float(score), hit["text"],
                   hit["source_file"], page, hit["source_identity"], hit["document_version"])


@dataclass(frozen=True)
class Claim:
    text: str
    evidence_refs: tuple[str, ...]
    quotations: tuple[str, ...]
    inference: bool = False


@dataclass(frozen=True)
class ResolvedCitation:
    evidence_ref: str
    source_file: str
    page_number: int
    document_version: str

    def render(self) -> str:
        return f"[{self.source_file}, PDF p. {self.page_number}]"


@dataclass(frozen=True)
class AnswerResult:
    status: ResultStatus
    answer: str | None = None
    claims: tuple[Claim, ...] = ()
    citations: tuple[tuple[ResolvedCitation, ...], ...] = ()
    reason: str | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {"status": self.status.value}
        if self.answer is not None:
            result["answer"] = self.answer
        if self.reason is not None:
            result["reason"] = self.reason
        if self.error is not None:
            result["error"] = self.error
        if self.claims:
            result["claims"] = [
                {"text": claim.text, "evidence_refs": list(claim.evidence_refs),
                 "quotations": list(claim.quotations), "inference": claim.inference,
                 "citations": [vars(c) for c in citations]}
                for claim, citations in zip(self.claims, self.citations)
            ]
        return result
