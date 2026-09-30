# Delivery phase plan

## Phase 1 — reliable ingestion and persistent retrieval — PASS

Phase 1 preserves approved-directory discovery, physical-page provenance, versioned deterministic point IDs, token-aware BGE embeddings, persistent Qdrant retrieval, idempotence, obsolete-version cleanup, and visible parsing/OCR diagnostics. It was verified on macOS/Python 3.12.14: 8 automated tests passed, the opt-in BGE/Qdrant test passed, and separate-process indexing/retrieval checks passed.

## Phase 2 — cited research answers and abstention — PASS

Implemented:

- Typed evidence, claim, resolved-citation, support, and final-result contracts.
- Injectable structured generation/verification adapters and pinned-SDK-compatible OpenAI implementation (`gpt-4o-mini` by default).
- Flat retriever-hit conversion, application-assigned evidence IDs, strict local response validation, stored-provenance citation resolution, and narrowly documented whitespace-only quote normalisation.
- A separate per-claim support decision; unsupported/uncertain claims cause machine-readable abstention and are never published.
- Explicit answered/abstained/error outcomes, bounded provider retries/output/time, untrusted-document boundaries, and resource-safe CLI workflows.
- Short factual answers and compact, separately cited comparisons through one policy path.
- Runnable five-case labelled evaluator with per-case failures, deterministic fake-adapter coverage, and an opt-in end-to-end BGE/Qdrant/OpenAI test.

The model support check is fallible and is not a zero-hallucination guarantee. Retrieval similarity is not treated as a probability or proof. An abstention means retrieved evidence did not support an answer, not that the fact is absent throughout the collection.

Verification on 30 September 2026: the original cloud proxy blocked installation. The user later verified `02a8bf0` on macOS/Python 3.12.14: 19 default tests passed (2 opt-in tests skipped), the real BGE/Qdrant test passed, and a live acceptance run passed all five cases. Initial API quota errors were resolved. An earlier funded run passed 4/5 with an undisclosed first-case error; its cause remains unknown.

Post-review changes tighten schema/type checks, handle refusals and incomplete responses, preserve JSON operational errors, expose safe provider codes and per-case diagnostics, and load `.env` in live acceptance. The user verified review-fix commit `3990573` locally on macOS/Python 3.12.14 on 30 September 2026: **44 default tests passed, 2 skipped**; the live Phase 2 test passed (**1 passed, 45 deselected**, 19.04 seconds), confirming all five acceptance cases. Phase 2 is PASS for this defined synthetic scope; reliability on arbitrary research collections remains to be evaluated.

## Phase 3 — conversation history and unresolved questions — PASS (deterministic scope)

Implemented:

- Environment-configured SQLite storage for explicit conversation scopes, ordered original/resolved questions, validated results/citations, abstention reasons, and UTC timestamps.
- Injectable reference resolution with strictly validated structured live-model output, an untrusted-history boundary, and a machine-readable clarification outcome rather than ambiguous guessing.
- Re-entry of every resolved question through approved-document retrieval and the complete Phase 2 citation/support policy; stored answers never serve as factual evidence.
- Durable unresolved records and append-only attempt history. Evidence abstentions open/reuse records, repeat abstentions stay open, supported retries resolve them, and operational failures preserve prior state.
- Stateless and conversation-aware `ask`, history and unresolved list/retry CLI commands, JSON/readable output, documented exit codes, and reliable SQLite/Qdrant cleanup.
- An injectable delivery protocol and previewable Slack-shaped answer/unresolved payload, without credentials or network delivery.
- Deterministic persistence/isolation/follow-up/clarification/trust/retry/CLI tests and an opt-in paid synthetic-PDF Phase 3 acceptance test.

The conversation ID is a caller-selected scope and is not authentication or multi-user access control. Live Slack delivery and authenticated isolation remain deferred. The Phase 3 live test must be reported separately from the deterministic suite.

### Phase 3 review verification — PASS

On 30 September 2026, the user verified `0349843` locally on macOS/Python 3.12.14: **52 default tests passed, 3 skipped**, and the original live Phase 3 test passed (**1 passed, 54 deselected**). Its displayed output showed the expected recovery outcome, participant follow-up with PDF-page citations, and an open unresolved mortality question.

Review fixes record resolver provider/schema failures as error turns without creating unresolved research items, report SQLite failures as clean CLI errors (including JSON), and close connections if schema initialization fails. The strengthened live test checks expected facts, physical page citations, conversation persistence after reopen, scope isolation, and the unresolved record/attempt.

The review environment ran the revised default suite with installed dependencies: **55 passed, 3 skipped**. Compilation also passed. The user subsequently verified review-fix commit `404f8f1` locally on macOS/Python 3.12.14 on 30 September 2026: **55 default tests passed, 3 skipped** in 4.20 seconds; the strengthened live Phase 3 test passed (**1 passed, 57 deselected**) in 22.66 seconds. Live assertions confirmed expected facts, physical-page citations, follow-up resolution, durable conversation state after reopen, scope isolation, and the persisted open unresolved record and initial attempt. Phase 3 is **PASS for this defined synthetic acceptance scope**. Model-based resolution/support remain fallible; authenticated isolation and live Slack transport remain deferred.

## Phase 4 — API, approved Drive folder, and browser interface — PASS (exercised acceptance scope)

Implemented a locally bound, single-worker FastAPI application with a server-configured bearer secret; bounded stateless/scoped questions; conversation, unresolved/retry, and ingestion endpoints; deterministic result shapes; and serialized ownership/cleanup of local SQLite/Qdrant resources. The Phase 2/3 answer and conversation services remain authoritative.

Approved-folder ingestion uses a narrowly shared read-only service account, direct PDFs only, pagination, safe stable Drive-ID filenames and provenance, bounded temporary downloads, validation and atomic replacement, visible partial failures, rename-stable identity, idempotent chunking, and preservation/reporting rather than automatic deletion of missing sources.

The browser page keeps its credential in memory, safely renders untrusted text, and provides conversations, question states and citations, unresolved retry, and approved-folder ingestion. Separate opt-in real API and Drive checks are provided; skips are not a pass. Both real checks subsequently passed locally as recorded below. Package installation was blocked by the review environment proxy, so FastAPI tests could not execute there; independent Drive and regression tests continued. Public deployment remains Phase 5.

On 30 September 2026, the user completed local verification on macOS/Python 3.12.14. The authenticated live API check passed (**1 passed, 66 deselected**, 7.13 seconds). After chunk-budget fixes through `ce64bbd`, the genuine approved-folder Drive check passed (**1 passed, 69 deselected**, 9.05 seconds). Browser ingestion indexed the user's research PDF with **30 points and no failures**. The user verified a supported answer (10%–20%, physical PDF page 1) against the paper and verified abstention for an unsupported Ghana 2040 forecast.

These results establish **PASS for the exercised single-owner API/Drive/browser acceptance scope**, not production or multi-user readiness. The Drive opt-in test checks listing/download in temporary storage; the browser check separately exercised indexing and answering. The API automated check preceded the chunk fix; the browser answered successfully after it. The user subsequently verified `eb02f27` on macOS/Python 3.12.14: **65 default tests passed, 5 opt-in tests skipped**, in 4.25 seconds. The skips are not additional live-test passes; API and Drive results are recorded separately above.

The chunk fix validates complete decoded embedding inputs, shrinks windows to fit, and ensures overlap cannot prevent progress. Ten focused ingestion/chunk/index tests and compilation passed in the review environment. The available reconstructed regression suite reported 62 passed, 6 skipped; this is not a complete dependency-enabled Phase 4 verification.

Replacement operations are not transactional across downloaded files, the Drive manifest, and Qdrant. A successfully downloaded replacement can replace the local PDF before indexing succeeds; failures before upsert retain old indexed evidence, but failures during upsert/old-version cleanup can leave mixed versions. This pilot limitation must be addressed before relying on robust update recovery in production. Public deployment remains Phase 5. This paragraph records the Phase 4 state; Phase 5 below addresses handled failures.

## Phase 5 — deployment, acceptance, and handover

Package and deploy selected components, add observability/backups, run stakeholder acceptance against approved documents, document operations, and hand over.


Review-fix verification (30 September 2026, Python 3.12 in the review environment): `python -m pytest -q` — **44 passed, 2 skipped**, using installed pinned dependencies and no SDK stub. The two opt-in tests were not run in the review environment; revised-branch live acceptance was subsequently completed successfully on the user's Mac. `python -m compileall -q src tests` also passed.


### Phase 5 implementation status — PARTIAL (30 September 2026)

Local packaging is implemented: Python 3.12, a non-root single-worker Uvicorn container, loopback-only Compose publication, runtime-only secrets, a read-only service-account mount, and persistent bind mounts for Qdrant, SQLite, Drive downloads/metadata, approved PDFs, and the embedding cache. Health checking, sanitized count-only ingestion logs, exclusive-storage ownership rules, and downtime-based whole-state backup/restore, upgrade, and rollback procedures are documented in the README.

Drive replacement is now coordinated with indexing. A candidate is downloaded and validated in staging; parsing/embedding finishes before mutation; prior Qdrant points and vectors remain available for rollback; and failures in upsert, obsolete-version cleanup, PDF/manifest publication restore the previous PDF, metadata, and searchable version. Failure-injection tests exercise embedding, post-write upsert, and cleanup failures. A crash at a cross-filesystem commit boundary, storage failure during rollback, or a second Qdrant error during rollback still requires restore from a consistent backup. This remains a one-process local design; missing Drive sources are retained.

Verification in this environment: `PYTHONPATH=. python -m pytest -q` passed (66 passed, 6 opt-in skips), `python -m compileall -q src tests` passed, and `git diff --check` passed. Docker and Docker Compose are unavailable, so Compose static validation, image build/start, restart/recreation persistence, and backup/restore are **NOT RUN**. Real authenticated API/Drive/model acceptance is also **NOT RUN** because it was not explicitly enabled or configured. Consequently Phase 5 remains **PARTIAL**. Local packaging completion is not public deployment: no hosting, public endpoint, TLS termination, multi-user support, or provider change is included.

### Local Phase 5 acceptance — PASS for the exercised single-owner scope

On 30 September 2026, the user verified review-fix revision `8e9fa0b` on an Apple Silicon Mac (macOS 26.6.2, Python 3.12.14, Docker Engine 29.6.1, Compose 5.3.0).

- Default regression: **74 passed, 5 opt-in skips**, 5.28 seconds; working tree clean.
- `docker compose config --quiet` succeeded; image build completed successfully in approximately 433 seconds.
- Compose startup reached healthy and `/health` returned `{"status":"ok","storage":"ready"}`.
- The container ingested the genuine approved Drive research PDF. Browser checks returned the user-verified 10%–20% GDP fact with physical PDF page 1 citation and abstained on the unsupported Ghana road-material question.
- After container removal/recreation, the user confirmed retained conversation history, the unresolved question, and a fresh cited answer without re-ingestion.
- With the service stopped, a whole-state archive of SQLite, Qdrant, Drive PDFs/metadata, and approved PDFs was created and its archive listing checked. Restore moved current state into a retained fallback directory and extracted the archive; the restored container reached healthy. The user reported the restore successful. Archive listing checks alone do not prove recoverability; the subsequent restore/start and API answer provide additional evidence.
- The authenticated live API test against the restored Docker service passed: **1 passed, 78 deselected**, 8.10 seconds.

This completes the exercised **local Docker pilot acceptance**, not public hosting or production readiness. Multi-PDF live acceptance was explicitly deferred by the user. The five default-suite skips are NOT RUN in this run, not additional passes. The standalone live Drive marker was not rerun for Phase 5; actual container Drive ingestion was exercised through the browser. Recovery behavior was verified with deterministic failure injection, not a live disk failure or crash. Cross-filesystem crash consistency and failed rollback still require operator recovery. The archive and fallback contain private document/conversation data and stay outside Git. Credentials remain separate from data backups.
