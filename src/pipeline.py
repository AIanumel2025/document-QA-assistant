"""Evidence-checked question answering pipeline."""

from typing import Protocol

from .generate import ModelAdapter, ModelProviderError
from .policy import PolicyViolation, parse_claims, parse_support, render_answer, validate_citations
from .schemas import AnswerResult, Evidence, ResultStatus, SupportStatus


ABSTENTION = "I couldn’t find a supported answer in the approved documents."


class Retriever(Protocol):
    def search(self, query: str, top_k: int = 5) -> list[dict]: ...


class AnswerPipeline:
    def __init__(self, retriever: Retriever, model: ModelAdapter, top_k: int = 5):
        self.retriever, self.model, self.top_k = retriever, model, top_k

    def ask(self, question: str) -> AnswerResult:
        if not question.strip():
            return AnswerResult(ResultStatus.ERROR, error="question must not be empty")
        try:
            hits = self.retriever.search(question, top_k=self.top_k)
            evidence = tuple(Evidence.from_hit(hit, f"E{i}") for i, hit in enumerate(hits, 1))
            if not evidence:
                return AnswerResult(ResultStatus.ABSTAINED, answer=ABSTENTION, reason="no_retrieved_evidence")
            generated = self.model.generate(question, evidence)
            if isinstance(generated, dict) and generated == {"claims": []}:
                return AnswerResult(ResultStatus.ABSTAINED, answer=ABSTENTION, reason="generator_found_insufficient_evidence")
            claims = parse_claims(generated)
            citations = validate_citations(claims, evidence)
            statuses = parse_support(self.model.verify(question, claims, evidence), claims)
            if any(status is not SupportStatus.SUPPORTED for status in statuses):
                reason = "uncertain_claim" if SupportStatus.UNCERTAIN in statuses else "unsupported_claim"
                return AnswerResult(ResultStatus.ABSTAINED, answer=ABSTENTION, reason=reason)
            return AnswerResult(ResultStatus.ANSWERED, render_answer(claims, citations), claims, citations)
        except RuntimeError as exc:
            # Retrieval/index failures and provider failures are operational errors.
            return AnswerResult(ResultStatus.ERROR, error=str(exc))
        except (PolicyViolation, ValueError) as exc:
            return AnswerResult(ResultStatus.ERROR, error=f"answer validation failed: {exc}")

