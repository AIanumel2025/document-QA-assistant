"""Runnable labelled acceptance evaluation (not a model-as-judge score)."""

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Callable

from .schemas import AnswerResult, ResultStatus


@dataclass(frozen=True)
class EvaluationCase:
    name: str
    question: str
    expected_status: ResultStatus
    expected_facts: tuple[str, ...]
    expected_sources: tuple[tuple[str, int], ...]


def load_cases(path: Path) -> tuple[EvaluationCase, ...]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return tuple(EvaluationCase(
        item["name"], item["question"], ResultStatus(item["expected_status"]),
        tuple(item.get("expected_facts", [])),
        tuple((source["source_file"], source["page_number"]) for source in item.get("expected_sources", [])),
    ) for item in raw)


def evaluate_cases(cases: tuple[EvaluationCase, ...], ask: Callable[[str], AnswerResult]) -> dict:
    results = []
    for case in cases:
        answer = ask(case.question)
        failures = []
        if answer.status is not case.expected_status:
            failures.append(f"expected {case.expected_status.value}, got {answer.status.value}")
        rendered = (answer.answer or "").casefold()
        for fact in case.expected_facts:
            if fact.casefold() not in rendered:
                failures.append(f"missing expected fact: {fact}")
        actual_sources = {(c.source_file, c.page_number) for group in answer.citations for c in group}
        for source in case.expected_sources:
            if source not in actual_sources:
                failures.append(f"missing source: {source[0]} PDF p. {source[1]}")
        results.append({"name": case.name, "passed": not failures, "failures": failures,
                        "actual_status": answer.status.value, "answer": answer.answer,
                        "reason": answer.reason, "error": answer.error})
    passed = sum(result["passed"] for result in results)
    return {"passed": passed, "total": len(results), "all_passed": passed == len(results), "cases": results}

