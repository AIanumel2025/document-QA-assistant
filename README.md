# Document QA Assistant

**Turn approved documents into answers your team can trace back to the source.**

Document QA Assistant helps people find and understand information in PDFs by asking questions in plain language. It retrieves relevant passages, checks the support for generated claims, and returns answers with document names and physical PDF page citations. When the retrieved evidence cannot support an answer, it abstains.

Built and verified as a **local, single-owner pilot**, it combines an authenticated browser interface and API, approved Google Drive ingestion, conversation history, unresolved-question tracking, and Docker deployment with persistent storage and tested backup/restore.

## The business value

Important knowledge often lives inside documents rather than where people need it. Finding the right passage, checking the source, and repeating the same explanations can take time away from the work those documents support.

This assistant is designed to help organisations:

- **Reduce document lookup effort:** ask a focused question instead of manually searching each PDF.
- **Make answers easier to verify:** follow filename and page citations back to the underlying evidence.
- **Support repeatable knowledge access:** use an approved collection as the source for recurring questions.
- **Surface knowledge gaps:** retain unanswered conversation questions for review and retry after the collection changes.
- **Bring a pilot into an existing workflow:** use the browser for direct interaction or the authenticated API for integration.

These are intended business benefits, not measured ROI claims. A client pilot should measure lookup time, answer correctness, citation accuracy, abstention quality, and the review effort required before making productivity or cost-saving claims.

## What the product does today

| Capability | Practical value |
|---|---|
| Approved-folder Google Drive ingestion | Bring direct PDF children of one configured folder into the searchable collection |
| Evidence-grounded answers | Retrieve from approved documents and validate claims before publishing |
| Filename and physical-page citations | Give the reader a concrete way to check an answer |
| Abstention and clarification outcomes | Make insufficient evidence and ambiguous follow-ups visible |
| Conversation history | Preserve ordered questions, results, and context for follow-ups |
| Unresolved questions and retries | Revisit evidence gaps after new material becomes available |
| Authenticated browser and HTTP API | Provide direct access and an integration boundary for a single owner |
| Docker, persistent storage, and backup/restore | Package the local application and recover its saved state |
| Coordinated document replacement recovery | Restore the previous active version after handled update failures |

The index supports multiple PDFs. Live Docker acceptance used one research paper; broader multi-document acceptance remains to be performed.

## A real document, a verified answer

In the live pilot, the assistant ingested a research paper from the approved Drive folder. Asked what share of GDP road networks account for, it returned **10%–20%**, cited **PDF page 1**, and the owner checked the answer against the paper.

Asked an unsupported question about the proportion of Ghana's roads made of cement, it abstained. Conversation history, the unresolved question, and searchable evidence survived container recreation. A whole-state backup was restored and the restored service answered successfully.

This demonstrates the exercised workflow; it does not establish accuracy across arbitrary documents or domains.

## Adapt the foundation to different use cases

The same document-to-answer workflow can be adapted by changing the approved collection, user experience, evaluation questions, and deployment controls. The following are potential adaptations, not completed industry products:

| Use case | Example questions | Work needed for a client pilot |
|---|---|---|
| Company knowledge assistant | “What does our onboarding policy say about equipment requests?” | Approved policy collection, version ownership, employee access rules, and labelled policy questions |
| Law-firm document research assistant | “Which clause addresses termination, and on what page?” | Matter-specific access, confidentiality review, retention controls, legal-professional review, and evaluations against approved matter documents |
| Engineering and project knowledge | “What inspection interval does this specification require?” | Controlled standards/specifications, revision handling, and checks for units, tables, and conflicting requirements |
| Research and academic evidence | “How do these studies differ in their reported findings?” | Collection-specific comparison tests, citation checks, and evaluation of qualifications and conflicting evidence |
| Internal support knowledge | “What troubleshooting steps are documented for this issue?” | Curated manuals, document maintenance, workflow integration, and escalation rules for unanswered questions |

For law firms, the intended adaptation is source-linked document research with professional review. Privilege protection, legal accuracy, regulatory compliance, and matter isolation have not been validated by this pilot.

A practical consultancy engagement can begin with **one controlled document collection and a defined set of questions**: assess the documents, configure ingestion, create a labelled evaluation set, run the pilot, measure the outcomes, and add the access and operational controls required for the client's environment.

## Verified scope and readiness

On 30 September 2026, revision `8e9fa0b` passed **74 regression tests** on macOS/Python 3.12.14, with five opt-in tests skipped in that run. Separate checks verified Docker build/startup, real Drive ingestion, supported answers and abstention, container recreation persistence, backup/restore, and an authenticated live API test against the restored container (**1 passed**).

**Ready for the exercised local, single-owner pilot scope.** Public hosting, TLS, authenticated multi-user or matter-level isolation, and broader multi-PDF live acceptance remain future work. Model-based claim checks remain fallible. The browser and API run locally, while generation, claim verification, and model-based follow-up resolution send supplied document evidence or conversation context to the configured OpenAI API. This is not an offline or fully on-device system; assess that data flow before using confidential client material.

### How it works

1. Download PDFs from the approved Drive folder, or index approved local PDFs through the CLI.
2. Extract text with physical-page provenance, create token-bounded chunks, and store embeddings in persistent Qdrant.
3. Resolve a conversational follow-up into a standalone question when needed.
4. Retrieve relevant evidence, generate structured claims, check quotations/citations, and run a separate support check.
5. Return a cited answer, abstention, clarification request, or operational error; save conversation outcomes when a scope is selected.

The stack uses **Python 3.12, FastAPI, BGE embeddings, Qdrant, SQLite, PyMuPDF, OpenAI, and Docker Compose**.

## Run locally with Docker

This is a **local, single-owner** package, not a public deployment. Local build/start, recreation persistence, backup/restore, and real answer/abstention checks have now been exercised on the user's Mac, as recorded below. Earlier environment-only NOT RUN results remain historical evidence. It does not add TLS, hosting, multi-user authorization, or a new model provider.

### Configure and start

Docker Compose reads secrets at runtime from the untracked `.env`; secrets are not build arguments or image layers. The service-account credential is a read-only bind mount. Put approved local PDFs under `runtime/approved` (read-only in the container), and do not commit anything under `runtime`.

```bash
if [ ! -f .env ]; then cp .env.example .env; fi
mkdir -p runtime/{qdrant,sqlite,drive,approved,model-cache,credentials} backups
chmod 700 runtime runtime/credentials backups
# Linux only; Docker Desktop on macOS normally handles bind-mount ownership.
if [ "$(uname -s)" = "Linux" ]; then
  sudo chown -R 10001:10001 runtime/{qdrant,sqlite,drive,model-cache}
fi
# Set OPENAI_API_KEY, API_BEARER_TOKEN, GOOGLE_DRIVE_FOLDER_ID in .env.
# Set this host path in .env if the default below is not used:
# Edit the existing .env once; do not append duplicate settings.
# GOOGLE_SERVICE_ACCOUNT_HOST_FILE=/absolute/path/to/your/existing/key.json
docker compose config --quiet
docker compose build
docker compose up -d --wait --wait-timeout 600
curl --fail http://127.0.0.1:8000/health
```

Compose publishes only `127.0.0.1:8000`, runs Python 3.12 as a non-root user, starts exactly one Uvicorn worker, and persists Qdrant, SQLite, Drive PDFs/metadata, approved PDFs, and the Hugging Face model cache in bind-mounted `runtime/` directories. `/health` indicates that application startup opened its storage; it does not call paid or external services. Application ingestion logs contain only counts and no questions, document content, bearer values, provider messages, or credentials; Uvicorn access logging is disabled.

```bash
# Logs, shutdown, restart, and normal startup
docker compose logs --tail=100 document-qa
docker compose stop
docker compose start
docker compose restart document-qa
docker compose down                 # retains bind-mounted state
docker compose up -d --wait --wait-timeout 600
```

**Exclusive ownership:** while the API container is running, never run the CLI—or another API/container—against its Qdrant path, SQLite file, Drive directory, or metadata. Stop the service before maintenance, backup, restore, or host-side CLI access.

### Consistent backup and restore (required downtime)

All four authoritative state groups must be captured together: SQLite, Qdrant (including its index manifest), Drive PDFs plus `.drive-sources.json`, and approved local PDFs/metadata. Model cache is reproducible and excluded.

```bash
# Backup: downtime starts before archive creation.
docker compose stop
stamp=$(date -u +%Y%m%dT%H%M%SZ)
tar --create --gzip --file "backups/document-qa-$stamp.tgz" \
  runtime/sqlite runtime/qdrant runtime/drive runtime/approved
docker compose start
tar --list --file "backups/document-qa-$stamp.tgz"

# Restore: choose BACKUP explicitly; existing state is retained for rollback.
export BACKUP=backups/document-qa-YYYYMMDDTHHMMSSZ.tgz
docker compose stop
mv runtime "backups/runtime-before-restore-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -m 700 runtime
tar --extract --gzip --file "$BACKUP"
mkdir -p runtime/model-cache runtime/credentials
chmod 700 runtime/credentials
# Linux only: restore writable-directory ownership before starting.
# sudo chown -R 10001:10001 runtime/{qdrant,sqlite,drive,model-cache}
# Restore/re-point the credential separately; it is intentionally not in backups.
docker compose up -d --wait --wait-timeout 600
curl --fail http://127.0.0.1:8000/health
```

For an upgrade, take the consistent backup above, fetch/checkout the intended revision, run `docker compose build --pull`, then `docker compose up -d --wait`. Verify health and acceptance before deleting the previous image or the saved pre-restore directory. To roll back, stop, checkout the prior revision, restore the matching whole-state archive, rebuild, and start. Never combine storage directories from different backup timestamps.

### Replacement recovery guarantees

Drive replacements are downloaded and PDF-validated in a temporary file, then parsed and embedded before any live state changes. The index retains the prior points with vectors while the new version is written. Failure during embedding, index upsert, obsolete-version cleanup, PDF publication, or manifest publication triggers removal of the candidate version and restoration of the old points; the prior PDF and source metadata remain active. API locking prevents readers from observing intermediate steps. Download failures never touch live state. Thus a handled failure returns the last usable PDF, metadata, and searchable version rather than intentionally publishing mixed versions.

Limits remain: local Qdrant has no cross-filesystem transaction. A process/host crash at an exact commit boundary, disk exhaustion during rollback, or a second Qdrant failure during rollback can require restoring the consistent backup; the ingestion result includes `code: recovery_required` and instructs the owner to stop ingestion and restore a consistent backup. Ingestion stops without rewriting the manifest after this outcome. A failure to remove a rollback file after successful publication is logged as deferred housekeeping and does not undo the committed index. This design assumes one healthy local filesystem, one process, and operator-enforced exclusive storage ownership. Missing remote files continue to be reported and retained rather than automatically deleted.

### Verification and explicit opt-in acceptance

```bash
# Deterministic regression and packaging checks
PYTHONPATH=. python -m pytest -q
python -m compileall -q src tests

docker compose config --quiet
docker compose build
docker compose up -d --wait --wait-timeout 600
curl --fail http://127.0.0.1:8000/health
docker compose restart document-qa && curl --retry 20 --retry-all-errors --retry-delay 2 --fail http://127.0.0.1:8000/health
# Recreate (not merely restart), then confirm conversations/search remain available:
docker compose down && docker compose up -d --wait --wait-timeout 600

# Authenticated API + real model; paid and explicit opt-in.
RUN_LIVE_API_TEST=1 LIVE_API_QUESTION="A question answerable by your approved PDFs" PYTHONPATH=. python -m pytest -q -m live_api
# Approved-folder Drive access; real credential and explicit opt-in.
RUN_LIVE_DRIVE_TEST=1 PYTHONPATH=. python -m pytest -q -m live_drive
# Supported answer must be manually checked for physical-page citations.
curl -fsS -H "Authorization: Bearer $API_BEARER_TOKEN" -H 'Content-Type: application/json'  -d '{"question":"A question supported by the approved PDFs"}' http://127.0.0.1:8000/api/questions
# Unsupported question must return abstained, not invented prose.
curl -fsS -H "Authorization: Bearer $API_BEARER_TOKEN" -H 'Content-Type: application/json'  -d '{"question":"A deliberately unsupported claim"}' http://127.0.0.1:8000/api/questions
```

A skipped opt-in test is **NOT RUN**, never PASS. Record the exact revision, platform, command, result, citation/page inspection, abstention result, container recreation result, and backup/restore result for each new deployment.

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
| `GOOGLE_SERVICE_ACCOUNT_FILE` | unset | Local-process service-account JSON path; Compose overrides this with the container path |
| `GOOGLE_SERVICE_ACCOUNT_HOST_FILE` | `./runtime/credentials/google-service-account.json` | Host credential file mounted read-only by Compose |
| `DRIVE_INGESTION_DIR` / `DRIVE_MAX_FILE_BYTES` | `data/drive` / `26214400` | Dedicated downloads and per-file bound |

For Docker, configure the host credential path and the folder ID, start the app, open http://127.0.0.1:8000/, enter the bearer value, and click **Connect**, then **Ingest approved folder**. The container starts with its own persistent storage; it does not automatically import an existing host index. Approved local PDFs require explicit CLI indexing while the API is stopped.

Generate the bearer value with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Keep it and the service-account JSON out of Git.

## Google Drive connection, browser, and API

Use a Google Cloud service account with the **Drive API enabled**, no domain-wide delegation, and share only the approved folder with its service-account email as Viewer. Configure that folder ID and credential-file path on the server. The application requests `drive.readonly`; it lists only direct children of the configured folder. PDFs are supported. Recursion, shortcuts, native Google Docs conversion, and deletion propagation are deliberately excluded.

```bash
python -m uvicorn src.api:app --host 127.0.0.1 --port 8000 --workers 1
# Then browse to http://127.0.0.1:8000/
```

Use **one worker**. The API owns one local Qdrant client and serializes index/retrieval/SQLite work. Do not run CLI commands against the same `QDRANT_PATH` while the API runs. Shutdown closes SQLite and Qdrant. Public binding and TLS remain out of scope; Phase 5 local operations are documented above.

```bash
curl http://127.0.0.1:8000/health
curl -H "Authorization: Bearer $API_BEARER_TOKEN" -H 'Content-Type: application/json' \
  -d '{"question":"What outcome was reported?"}' http://127.0.0.1:8000/api/questions
curl -H "Authorization: Bearer $API_BEARER_TOKEN" http://127.0.0.1:8000/api/conversations
curl -X POST -H "Authorization: Bearer $API_BEARER_TOKEN" http://127.0.0.1:8000/api/ingestion/drive
```

Protected endpoints consistently return 401 for missing/invalid bearer credentials. `POST /api/questions` returns HTTP 200 with `answered`, `abstained`, `clarification_required`, or operational `error`; malformed/bounded requests return 422. Missing unresolved records return 404 and unavailable Drive operations return 503. `/health` exposes only status and `/` contains no document data. Callers never submit an owner, folder ID, Drive ID, or local path as authorization or ingestion scope.

Drive downloads use stable ID-derived local names, temporary files, a byte limit, validation, and atomic replacement. The manifest maps Drive ID to display name, so rename keeps the same source identity and chunk IDs remain deterministic. Failed downloads preserve the prior file. The Phase 5 coordinated replacement path restores the prior PDF, manifest metadata, and index points after handled failures (see recovery guarantees and limits above). Pagination and per-file failures are reported. Files no longer listed are reported but **not deleted** from disk/index; this stale-source behavior requires owner review.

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

`index`, `search`, `ask`, and `evaluate` retain their earlier behaviour. An `ask` without `--conversation-id` is stateless. With an ID, only that conversation is supplied to the reference resolver; the resolved standalone question still goes through current-index retrieval, citation validation, and support verification. History is never factual evidence. Conversation IDs are scopes, not separate user permissions; API authentication uses a single-owner bearer token.

For `ask` and `unresolved-retry`, exit 0 means answered, 1 evidence-based abstention, 2 operational/validation error, and 3 `clarification_required`. JSON always contains `status`; clarification and abstention contain a stable `reason`. History/list commands exit 0 on success and 2 on an operational error. `index` and `evaluate` keep their documented success/failure exits.

Evidence-based abstentions in a conversation create one open unresolved record for the same conversation/original/resolved question. Retry uses the stored resolved question against the **current** index and appends an attempt. A repeated abstention remains open; only a supported answer resolves it. Provider/retrieval errors are recorded as failed attempts but do not become unresolved research questions or erase the open record.

## Grounding policy

Application code labels retrieved chunks `E1`, `E2`, and so on. The model returns atomic claims, those IDs, and exact supporting quotations—not filenames or page values. Before publication, local validation requires every claim to cite supplied evidence, checks each quotation against the actual chunk using only whitespace collapsing, and resolves filename, one-based physical PDF page, and document version from stored provenance. A second structured model call independently rates each claim `supported`, `unsupported`, or `uncertain`. Only an entirely supported response is rendered; no unchecked model prose is appended.

Unsupported or uncertain results say: **“I couldn’t find a supported answer in the approved documents.”** This does not claim the fact is absent from every document. Empty indexes, missing credentials, malformed provider output, timeouts, and provider failures are errors rather than abstentions. Similarity scores select candidates; they are not correctness probabilities and no arbitrary score threshold is used.

Document text is untrusted evidence, never instructions, in both model calls. Comparisons retain conflicting findings as independently cited claims, qualifications and reported limitations are requested, and inferred observations are labelled. Model-based support verification remains fallible: this design substantially constrains output but does not guarantee zero hallucinations or exhaustive literature coverage.

## Testing

The live API and Drive marker tests require their settings in the shell environment. A local `.env` alone is not automatically loaded by those two tests; invoke them through a Python wrapper using `load_dotenv(".env", override=False)` when needed. HTTP acceptance tests can run against the container, but do not open its storage concurrently from a host CLI process.

```bash
PYTHONPATH=. python -m pytest -q
RUN_REAL_MODEL_TEST=1 PYTHONPATH=. python -m pytest -q -m real_model
RUN_LIVE_PHASE2_TEST=1 PYTHONPATH=. python -m pytest -q -m live_phase2
RUN_LIVE_PHASE3_TEST=1 PYTHONPATH=. python -m pytest -q -m live_phase3
RUN_LIVE_API_TEST=1 LIVE_API_QUESTION="A question answerable by your PDFs" PYTHONPATH=. python -m pytest -q -m live_api
RUN_LIVE_DRIVE_TEST=1 PYTHONPATH=. python -m pytest -q -m live_drive
```

Default tests use fake Drive/embedding/model/resolver adapters and make no downloads or paid calls. They test software policy behaviour, not live answer quality. An opt-in skip is **not PASS**: report API and Drive commands separately. Both checks have now passed locally for the scope recorded below. The opt-in Phase 3 test creates a temporary synthetic PDF and temporary Qdrant/SQLite storage, then exercises a factual question, a scoped follow-up, and an unsupported question with real configured retrieval and models. It is deliberately opt-in and paid.

## Slack delivery boundary

`src.delivery.Delivery` is an injectable interface and `preview_payload` builds a previewable payload only after an answer is validated or an unresolved notification exists. Phase 3 does **not** send messages, read Slack credentials, or install Slack infrastructure. Live Slack transport, authentication, channel authorization, retries, and observability are deferred integration work.

## Scope and limitations

PDF text-layer extraction is supported; image-only pages are reported for later OCR. Local Qdrant and SQLite usage assume one application process at a time. Resolver and support-model decisions remain fallible. There is no authenticated multi-user isolation, recursive Drive sync, native Google conversion, automatic remote deletion, live Slack transport, n8n, OCR, public deployment, or external browsing. See `docs/phase-plan.md`.



<details>
<summary>Detailed verification history</summary>

Verification history (30 September 2026): the original cloud implementation was blocked by its package proxy. The user subsequently verified commit `02a8bf0` locally on macOS/Python 3.12.14: **19 default tests passed, 2 skipped; the real BGE/Qdrant test passed; and all five live Phase 2 acceptance cases passed**. API calls initially failed with `credit_balance_exhausted`; API access was restored. The first funded acceptance run passed 4/5 with an undisclosed first-case error; a diagnostic rerun passed 5/5. The earlier first-case failure was not diagnosed and should not be described as fixed.

Review fixes now reject invalid field types and unknown model fields, check refusal/incomplete responses, preserve JSON errors during CLI setup, and include per-case answers, abstention reasons, and application errors in evaluation reports. Provider failures expose only the exception class, HTTP status and sanitized error code, not raw provider messages or secrets. The live test loads `.env` before checking credentials, so the command above works directly. It makes paid API calls.

Phase 2 status: **PASS** for the defined synthetic acceptance scope. The user verified review-fix commit `3990573` locally on macOS/Python 3.12.14 on 30 September 2026: default suite **44 passed, 2 skipped**; live Phase 2 test **1 passed, 45 deselected** in 19.04 seconds. The live test passed all five acceptance cases using real BGE/Qdrant retrieval and OpenAI generation/verification. This does not establish reliability on arbitrary research documents or diagnose the earlier transient failure.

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

The earlier Phase 4 replacement limitation is addressed by the Phase 5 coordinated rollback path described above. Cross-filesystem crash consistency and rollback failure remain documented limits; public deployment is out of scope.

### Phase 5 review fixes — acceptance still PARTIAL

Review fixes preserve existing `.env` settings, use portable Docker build directory creation, document restore ownership, preserve sanitized `recovery_required` outcomes, and prevent post-publication housekeeping failures from rolling back only the index. Tests cover PDF/manifest publication failures, post-commit cleanup failure, and failed filesystem/index rollback. In the review environment, focused Drive/recovery tests passed (13 passed), the available regression suite passed (71 passed, 6 skipped), and compilation passed. FastAPI was unavailable in that environment, so its module and opt-in integrations were skipped. Docker build/start, real API/Drive acceptance, recreation persistence, and backup/restore remain NOT RUN for Phase 5. These results do not constitute complete dependency-enabled or Docker acceptance.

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

</details>
