"""Local citation and support policy. Model metadata is never trusted."""

import re
from typing import Any

from .schemas import Claim, Evidence, ResolvedCitation, SupportStatus


class PolicyViolation(ValueError):
    pass


def _normalise_quote(value: str) -> str:
    """Permit only Unicode whitespace collapsing and surrounding-space removal."""
    return re.sub(r"\s+", " ", value).strip()


def parse_claims(payload: Any) -> tuple[Claim, ...]:
    if not isinstance(payload, dict) or set(payload) != {"claims"} or not isinstance(payload.get("claims"), list):
        raise PolicyViolation("generation output must contain a claims array")
    claims = []
    for item in payload["claims"]:
        if not isinstance(item, dict) or not isinstance(item.get("text"), str) or not item["text"].strip():
            raise PolicyViolation("each claim must contain non-empty text")
        if set(item) != {"text", "evidence_refs", "quotations", "inference"}:
            raise PolicyViolation("claim fields do not match the required schema")
        if type(item["inference"]) is not bool:
            raise PolicyViolation("inference must be a boolean")
        refs, quotes = item.get("evidence_refs"), item.get("quotations")
        if not isinstance(refs, list) or not refs or not all(isinstance(v, str) and v.strip() for v in refs):
            raise PolicyViolation("every substantive claim must cite evidence")
        if not isinstance(quotes, list) or len(quotes) != len(refs) or not all(isinstance(v, str) and v.strip() for v in quotes):
            raise PolicyViolation("every evidence reference must have a supporting quotation")
        claims.append(Claim(item["text"].strip(), tuple(refs), tuple(quotes), item["inference"]))
    if not claims:
        raise PolicyViolation("generation produced no claims")
    return tuple(claims)


def validate_citations(claims: tuple[Claim, ...], evidence: tuple[Evidence, ...]) -> tuple[tuple[ResolvedCitation, ...], ...]:
    supplied = {item.reference: item for item in evidence}
    resolved = []
    for claim in claims:
        claim_citations = []
        for ref, quotation in zip(claim.evidence_refs, claim.quotations):
            item = supplied.get(ref)
            if item is None:
                raise PolicyViolation(f"invented evidence reference: {ref}")
            normal_quote = _normalise_quote(quotation)
            if normal_quote not in _normalise_quote(item.text):
                raise PolicyViolation(f"quotation for {ref} does not occur in retrieved evidence")
            claim_citations.append(ResolvedCitation(ref, item.source_file, item.page_number, item.document_version))
        resolved.append(tuple(claim_citations))
    return tuple(resolved)


def parse_support(payload: Any, claims: tuple[Claim, ...]) -> tuple[SupportStatus, ...]:
    if not isinstance(payload, dict) or set(payload) != {"assessments"} or not isinstance(payload.get("assessments"), list):
        raise PolicyViolation("verification output must contain an assessments array")
    values = payload["assessments"]
    if len(values) != len(claims):
        raise PolicyViolation("verification did not assess every claim")
    statuses = []
    for index, assessment in enumerate(values):
        if not isinstance(assessment, dict) or set(assessment) != {"claim_index", "status"} or type(assessment.get("claim_index")) is not int or assessment["claim_index"] != index:
            raise PolicyViolation("verification claim indexes are incomplete or out of order")
        try:
            statuses.append(SupportStatus(assessment.get("status")))
        except ValueError as exc:
            raise PolicyViolation("verification returned an invalid support status") from exc
    return tuple(statuses)


def render_answer(claims: tuple[Claim, ...], citations: tuple[tuple[ResolvedCitation, ...], ...]) -> str:
    lines = []
    for claim, claim_citations in zip(claims, citations):
        prefix = "Inference: " if claim.inference else ""
        unique = list(dict.fromkeys(citation.render() for citation in claim_citations))
        lines.append(f"{prefix}{claim.text} {' '.join(unique)}")
    return "\n".join(lines)

