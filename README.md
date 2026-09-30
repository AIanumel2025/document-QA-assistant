# Document QA Assistant — Phase 4

This project indexes approved PDFs in persistent Qdrant storage and answers questions **only** through retrieved document evidence. Phase 4 adds a bearer-authenticated single-owner API, ingestion from exactly one server-approved Google Drive folder, and a compact browser interface. It does not browse or fall back to external knowledge. This is not authenticated multi-user isolation.

## Setup and configuration

Python 3.12 is the supported runtime.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
if [ ! -f .env ]; then cp .env.example .env; fi
```

Existing `.env` files are not overwritten. Configure:

| Variable | Default | Purpose |
|---|---|---|
| `APPROVED_SOURCE_DIR` | `data/raw` | Sole directory from which PDFs may be indexed |
| `QDRANT_PATH` | `data/qdrant` | Persistent Qdrant storage |
| `QDRANT_COLLECTION` | `research_documents` | Collection name |
| `CONVERSATION_DB_PATH` | `data/conversations.sqlite3` | SQLite conversation and unresolved-question database |
| `EMBEDDING_MODEL` | `BAAI/bge-base-en-v1.5` | Retrieval embedding model |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `384` / `48` | Token-aware chunking controls |
| `OPENAI_API_KEY` | unset | Required for `ask` and live evaluation; never logged |
| `LLM_MODEL` | `gpt-4o-mini` | Generation and verification model |
| `LLM_TIMEOUT_SECONDS` | `30` | Per-provider-call timeout |
| `LLM_MAX_OUTPUT_TOKENS` | `1200` | Bound for each structured response |
| `API_BEARER_TOKEN` | unset | Required strong single-owner bearer secret |
| `API_HOST` / `API_PORT` | `127.0.0.1` / `8000` | Local-only bind by default |
| `API_MAX_QUESTION_CHARS` / `API_MAX_HISTORY_TURNS` / `API_MAX_TOP_K` | `4000` / `20` / `10` | API/model input and retrieval bounds |
| `GOOGLE_DRIVE_FOLDER_ID` | unset | The one approved, server-selected Drive folder |
| `GOOGLE_SERVICE_ACCOUNT_FILE` | unset | Server-side service-account JSON path; never returned to clients |
| `DRIVE_INGESTION_DIR` / `DRIVE_MAX_FILE_BYTES` | `data/drive` / `26214400` | Dedicated downloads and per-file bound |

Generate the bearer value with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Keep it and the service-account JSON out of Git.

## Phase 4 server and browser

Use a Google Cloud service account with the **Drive API enabled**, no domain-wide delegation, and share only the approved folder with its service-account email as Viewer. Configure that folder ID and credential-file path on the server. The application requests `drive.readonly`; it lists only direct children of the configured folder. PDFs are supported. Recursion, shortcuts, native Google Docs conversion, and deletion propagation are deliberately excluded.

```bash
python -m uvicorn src.api:app --host 127.0.0.1 --port 8000 --workers 1
# Then browse to http://127.0.0.1:8000/
```

Use **one worker**. The API owns one local Qdrant client and serializes index/retrieval/SQLite work. Do not run CLI commands against the same `QDRANT_PATH` while the API runs. Shutdown closes SQLite and Qdrant. Public binding, TLS, deployment, backups, and observability remain Phase 5.

```bash
curl http://127.0.0.1:8000/health
curl -H "Authorization: Bearer $API_BEARER_TOKEN" -H 'Content-Type: application/json' \
  -d '{"question":"What outcome was reported?"}' http://127.0.0.1:8000/api/questions
curl -H "Authorization: Bearer $API_BEARER_TOKEN" http://127.0.0.1:8000/api/conversations
curl -X POST -H "Authorization: Bearer $API_BEARER_TOKEN" http://127.0.0.1:8000/api/ingestion/drive
```

Protected endpoints consistently return 401 for missing/invalid bearer credentials. `POST /api/questions` returns HTTP 200 with `answered`, `abstained`, `clarification_required`, or operational `error`; malformed/bounded requests return 422. Missing unresolved records return 404 and unavailable Drive operations return 503. `/health` exposes only status and `/` contains no document data. Callers never submit an owner, folder ID, Drive ID, or local path as authorization or ingestion scope.

Drive downloads use stable ID-derived local names, temporary files, a byte limit, validation, and atomic replacement. The manifest maps Drive ID to display name, so rename keeps the same source identity and chunk IDs remain deterministic. Failed downloads preserve the prior file. Indexing failures before upsert preserve prior indexed evidence; file/manifest/index replacement is not transactional (see verification limitations below). Pagination and per-file failures are reported. Files no longer listed are reported but **not deleted** from disk/index; this stale-source behavior requires owner review.

## Commands

```bash
python -m src.cli index --source-dir data/raw
python -m src.cli search "What was the reported outcome?" --top-k 5
python -m src.cli ask "What outcome did the study report?"
python -m src.cli ask "What outcome did the study report?" --json
python -m src.cli ask "What outcome did the study report?" --conversation-id review-42
python -m src.cli ask "Who participated in that study?" --conversation-id review-42 --json
python -m src.cli conversation-history review-42
python -m src.cli conversation-history review-42 --json
python -m src.cli unresolved-list
python -m src.cli unresolved-list --all --json
python -m src.cli unresolved-retry 1 --json
python -m src.cli evaluate --cases docs/evaluation-fixtures.json
```

`index`, `search`, `ask`, and `evaluate` retain their earlier behaviour. An `ask` without `--conversation-id` is stateless. With an ID, only that conversation is supplied to the reference resolver; the resolved standalone question still goes through current-index retrieval, citation validation, and support verification. History is never factual evidence. IDs are scopes, not authenticated user isolation; authentication is Phase 4 work.

For `ask` and `unresolved-retry`, exit 0 means answered, 1 evidence-based abstention, 2 operational/validation error, and 3 `clarification_required`. JSON always contains `status`; clarification and abstention contain a stable `reason`. History/list commands exit 0 on success and 2 on an operational error. `index` and `evaluate` keep their documented success/failure exits.

Evidence-based abstentions in a conversation create one open unresolved record for the same conversation/original/resolved question. Retry uses the stored resolved question against the **current** index and appends an attempt. A repeated abstention remains open; only a supported answer resolves it. Provider/retrieval errors are recorded as failed attempts but do not become unresolved research questions or erase the open record.

## Grounding policy

Application code labels retrieved chunks `E1`, `E2`, and so on. The model returns atomic claims, those IDs, and exact supporting quotations—not filenames or page values. Before publication, local validation requires every claim to cite supplied evidence, checks each quotation against the actual chunk using only whitespace collapsing, and resolves filename, one-based physical PDF page, and document version from stored provenance. A second structured model call independently rates each claim `supported`, `unsupported`, or `uncertain`. Only an entirely supported response is rendered; no unchecked model prose is appended.

Unsupported or uncertain results say: **“I couldn’t find a supported answer in the approved documents.”** This does not claim the fact is absent from every document. Empty indexes, missing credentials, malformed provider output, timeouts, and provider failures are errors rather than abstentions. Similarity scores select candidates; they are not correctness probabilities and no arbitrary score threshold is used.

Document text is untrusted evidence, never instructions, in both model calls. Comparisons retain conflicting findings as independently cited claims, qualifications and reported limitations are requested, and inferred observations are labelled. Model-based support verification remains fallible: this design substantially constrains output but does not guarantee zero hallucinations or exhaustive literature coverage.

## Testing

```bash
PYTHONPATH=. python -m pytest -q
RUN_REAL_MODEL_TEST=1 PYTHONPATH=. python -m pytest -q -m real_model
RUN_LIVE_PHASE2_TEST=1 PYTHONPATH=. python -m pytest -q -m live_phase2
RUN_LIVE_PHASE3_TEST=1 PYTHONPATH=. python -m pytest -q -m live_phase3
RUN_LIVE_API_TEST=1 LIVE_API_QUESTION="A question answerable by your PDFs" PYTHONPATH=. python -m pytest -q -m live_api
RUN_LIVE_DRIVE_TEST=1 PYTHONPATH=. python -m pytest -q -m live_drive
```

Default tests use fake Drive/embedding/model/resolver adapters and make no downloads or paid calls. They test software policy behaviour, not live answer quality. An opt-in skip is **not PASS**: report API and Drive commands separately. Both checks have now passed locally for the scope recorded below. The opt-in Phase 3 test creates a temporary synthetic PDF and temporary Qdrant/SQLite storage, then exercises a factual question, a scoped follow-up, and an unsupported question with real configured retrieval and models. It is deliberately opt-in and paid.

Verification history (30 September 2026): the original cloud implementation was blocked by its package proxy. The user subsequently verified commit `02a8bf0` locally on macOS/Python 3.12.14: **19 default tests passed, 2 skipped; the real BGE/Qdrant test passed; and all five live Phase 2 acceptance cases passed**. API calls initially failed with `credit_balance_exhausted`; API access was restored. The first funded acceptance run passed 4/5 with an undisclosed first-case error; a diagnostic rerun passed 5/5. The earlier first-case failure was not diagnosed and should not be described as fixed.

Review fixes now reject invalid field types and unknown model fields, check refusal/incomplete responses, preserve JSON errors during CLI setup, and include per-case answers, abstention reasons, and application errors in evaluation reports. Provider failures expose only the exception class, HTTP status and sanitized error code, not raw provider messages or secrets. The live test loads `.env` before checking credentials, so the command above works directly. It makes paid API calls.

Phase 2 status: **PASS** for the defined synthetic acceptance scope. The user verified review-fix commit `3990573` locally on macOS/Python 3.12.14 on 30 September 2026: default suite **44 passed, 2 skipped**; live Phase 2 test **1 passed, 45 deselected** in 19.04 seconds. The live test passed all five acceptance cases using real BGE/Qdrant retrieval and OpenAI generation/verification. This does not establish reliability on arbitrary research documents or diagnose the earlier transient failure.

## Slack delivery boundary

`src.delivery.Delivery` is an injectable interface and `preview_payload` builds a previewable payload only after an answer is validated or an unresolved notification exists. Phase 3 does **not** send messages, read Slack credentials, or install Slack infrastructure. Live Slack transport, authentication, channel authorization, retries, and observability are deferred integration work.

## Scope and limitations

PDF text-layer extraction is supported; image-only pages are reported for later OCR. Local Qdrant and SQLite usage assume one application process at a time. Resolver and support-model decisions remain fallible. There is no authenticated multi-user isolation, recursive Drive sync, native Google conversion, automatic remote deletion, live Slack transport, n8n, OCR, deployment, or external browsing. See `docs/phase-plan.md`.


Review-fix verification (30 September 2026, Python 3.12 in the review environment): `python -m pytest -q` — **44 passed, 2 skipped**, using installed pinned dependencies and no SDK stub. The two opt-in tests were not run in the review environment; revised-branch live acceptance was subsequently completed successfully on the user's Mac. `python -m compileall -q src tests` also passed.


### Phase 3 review verification — PASS

On 30 September 2026, the user verified `0349843` locally on macOS/Python 3.12.14: **52 default tests passed, 3 skipped**, and the original live Phase 3 test passed (**1 passed, 54 deselected**). Its displayed output showed the expected recovery outcome, participant follow-up with PDF-page citations, and an open unresolved mortality question.

Review fixes record resolver provider/schema failures as error turns without creating unresolved research items, report SQLite failures as clean CLI errors (including JSON), and close connections if schema initialization fails. The strengthened live test checks expected facts, physical page citations, conversation persistence after reopen, scope isolation, and the unresolved record/attempt.

The review environment ran the revised default suite with installed dependencies: **55 passed, 3 skipped**. Compilation also passed. The user subsequently verified review-fix commit `404f8f1` locally on macOS/Python 3.12.14 on 30 September 2026: **55 default tests passed, 3 skipped** in 4.20 seconds; the strengthened live Phase 3 test passed (**1 passed, 57 deselected**) in 22.66 seconds. Live assertions confirmed expected facts, physical-page citations, follow-up resolution, durable conversation state after reopen, scope isolation, and the persisted open unresolved record and initial attempt. Phase 3 is **PASS for this defined synthetic acceptance scope**. Model-based resolution/support remain fallible; authenticated isolation and live Slack transport remain deferred.


### Phase 4 review verification — PASS (exercised acceptance scope)

On 30 September 2026, the review environment ran `python -m compileall -q src tests` successfully and the available default suite reported **59 passed, 6 skipped**. One skip is the Phase 4 API module because the environment package proxy blocked installation of FastAPI; the other opt-in tests require explicit configuration. Fake-Drive tests ran. The real authenticated API and approved Drive checks were not configured and therefore did not pass. That original run was **PARTIAL**; subsequent local verification is recorded below.

On 30 September 2026, the user completed local verification on macOS/Python 3.12.14. The authenticated live API check passed (**1 passed, 66 deselected**, 7.13 seconds). After chunk-budget fixes through `ce64bbd`, the genuine approved-folder Drive check passed (**1 passed, 69 deselected**, 9.05 seconds). Browser ingestion indexed the user's research PDF with **30 points and no failures**. The user verified a supported answer (10%–20%, physical PDF page 1) against the paper and verified abstention for an unsupported Ghana 2040 forecast.

These results establish **PASS for the exercised single-owner API/Drive/browser acceptance scope**, not production or multi-user readiness. The Drive opt-in test checks listing/download in temporary storage; the browser check separately exercised indexing and answering. The API automated check preceded the chunk fix; the browser answered successfully after it. The user subsequently verified `eb02f27` on macOS/Python 3.12.14: **65 default tests passed, 5 opt-in tests skipped**, in 4.25 seconds. The skips are not additional live-test passes; API and Drive results are recorded separately above.

The chunk fix validates complete decoded embedding inputs, shrinks windows to fit, and ensures overlap cannot prevent progress. Ten focused ingestion/chunk/index tests and compilation passed in the review environment. The available reconstructed regression suite reported 62 passed, 6 skipped; this is not a complete dependency-enabled Phase 4 verification.

Replacement operations are not transactional across downloaded files, the Drive manifest, and Qdrant. A successfully downloaded replacement can replace the local PDF before indexing succeeds; failures before upsert retain old indexed evidence, but failures during upsert/old-version cleanup can leave mixed versions. This pilot limitation must be addressed before relying on robust update recovery in production. Public deployment remains Phase 5.
