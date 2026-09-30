# Delivery phase plan

## Phase 1 — reliable ingestion and persistent retrieval — PASS

Phase 1 preserves approved-directory discovery, physical-page provenance, versioned deterministic point IDs, token-aware BGE embeddings, persistent Qdrant retrieval, idempotence, obsolete-version cleanup, and visible parsing/OCR diagnostics. It was verified on macOS/Python 3.12.14: 8 automated tests passed, the opt-in BGE/Qdrant test passed, and separate-process indexing/retrieval checks passed.

## Phase 2 — cited research answers and abstention — PARTIAL (live verification pending)

Implemented:

- Typed evidence, claim, resolved-citation, support, and final-result contracts.
- Injectable structured generation/verification adapters and pinned-SDK-compatible OpenAI implementation (`gpt-4o-mini` by default).
- Flat retriever-hit conversion, application-assigned evidence IDs, strict local response validation, stored-provenance citation resolution, and narrowly documented whitespace-only quote normalisation.
- A separate per-claim support decision; unsupported/uncertain claims cause machine-readable abstention and are never published.
- Explicit answered/abstained/error outcomes, bounded provider retries/output/time, untrusted-document boundaries, and resource-safe CLI workflows.
- Short factual answers and compact, separately cited comparisons through one policy path.
- Runnable five-case labelled evaluator with per-case failures, deterministic fake-adapter coverage, and an opt-in end-to-end BGE/Qdrant/OpenAI test.

The model support check is fallible and is not a zero-hallucination guarantee. Retrieval similarity is not treated as a probability or proof. An abstention means retrieved evidence did not support an answer, not that the fact is absent throughout the collection.

Verification in the current container on 30 September 2026 is blocked by the package proxy returning HTTP 403 while installing the already-pinned requirements. The implementation is therefore PARTIAL: live acceptance was not run and Phase 2 must not be marked PASS. Run the commands in README in a configured Python 3.12 environment; record deterministic and live results separately.

## Phase 3 — conversation history and unresolved questions

Add scoped conversation state, follow-up resolution, Slack delivery, and durable handling of unresolved questions.

## Phase 4 — API, approved Drive folder, and chosen interface

Add an authenticated API, ingestion from one explicitly approved Drive folder, and the stakeholder-selected interface while preserving source authorization and provenance.

## Phase 5 — deployment, acceptance, and handover

Package and deploy selected components, add observability/backups, run stakeholder acceptance against approved documents, document operations, and hand over.
