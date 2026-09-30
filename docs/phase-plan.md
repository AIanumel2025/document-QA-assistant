# Delivery phase plan

## Phase 1 — reliable ingestion and persistent retrieval

Implemented:

- Approved-directory PDF discovery and path enforcement.
- SHA-256 document versions plus filename, relative source identity, title, and one-based physical-page provenance.
- Visible blank-page, OCR-needed, no-text, parsing, embedding, and indexing diagnostics.
- BGE-tokenizer-aware chunks that include title metadata and special tokens in their limit.
- Passage embeddings without the retrieval instruction; instructed query embeddings.
- Deterministic location/version/page/chunk UUID point IDs.
- Persistent local Qdrant writes, idempotent re-indexing, and old-version cleanup after successful replacement.
- Restart-safe evidence retrieval and CLI workflows.
- Fast synthetic test coverage and an opt-in real-model persistence smoke test. On 2026-09-30, installation stopped at `PyMuPDF==1.24.14` because the package-index proxy returned HTTP 403. Syntax checks passed, but dependency-backed tests, real BGE verification, and separate-process CLI verification could not run; Phase 1 therefore remains PARTIAL rather than PASS.

Reliability boundary: PDF text-layer extraction is supported. Image-only pages are reported for OCR rather than silently accepted. Multi-file indexing can be partial and the command returns a non-zero status whenever any file fails. This pilot assumes a single process accesses the local Qdrant path at a time.

## Phase 2 — cited research answers and abstention

Add grounded response generation, per-claim filename/page citations, citation validation, evaluation datasets, and explicit abstention when retrieved evidence is insufficient. Replace the deliberately unimplemented evaluator methods.

## Phase 3 — conversation history and unresolved questions

Add scoped conversation state, follow-up question resolution, and a durable workflow for recording and revisiting unresolved research questions.

## Phase 4 — API, approved Drive folder, and chosen interface

Add an authenticated API, ingestion from one explicitly approved Drive folder, and the stakeholder-selected interface. Preserve source authorization and provenance end to end.

## Phase 5 — deployment, acceptance, and handover

Package and deploy the selected components, add observability and backups, run acceptance tests against approved documents, document operations, and complete stakeholder handover.
