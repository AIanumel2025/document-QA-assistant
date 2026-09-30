# Document QA Assistant — Phase 3

This project indexes approved local PDFs in persistent Qdrant storage and answers questions **only** through retrieved document evidence. Phase 3 adds explicitly scoped SQLite conversation history, follow-up resolution, durable unresolved questions, and a preview-only delivery boundary. It does not browse or fall back to external knowledge.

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
```

Default tests use fake embedding/model/resolver adapters and make no downloads or paid calls. They test software policy behaviour, not live answer quality. The opt-in Phase 3 test creates a temporary synthetic PDF and temporary Qdrant/SQLite storage, then exercises a factual question, a scoped follow-up, and an unsupported question with real configured retrieval and models. It is deliberately opt-in and paid.

Verification history (30 September 2026): the original cloud implementation was blocked by its package proxy. The user subsequently verified commit `02a8bf0` locally on macOS/Python 3.12.14: **19 default tests passed, 2 skipped; the real BGE/Qdrant test passed; and all five live Phase 2 acceptance cases passed**. API calls initially failed with `credit_balance_exhausted`; API access was restored. The first funded acceptance run passed 4/5 with an undisclosed first-case error; a diagnostic rerun passed 5/5. The earlier first-case failure was not diagnosed and should not be described as fixed.

Review fixes now reject invalid field types and unknown model fields, check refusal/incomplete responses, preserve JSON errors during CLI setup, and include per-case answers, abstention reasons, and application errors in evaluation reports. Provider failures expose only the exception class, HTTP status and sanitized error code, not raw provider messages or secrets. The live test loads `.env` before checking credentials, so the command above works directly. It makes paid API calls.

Phase 2 status: **PASS** for the defined synthetic acceptance scope. The user verified review-fix commit `3990573` locally on macOS/Python 3.12.14 on 30 September 2026: default suite **44 passed, 2 skipped**; live Phase 2 test **1 passed, 45 deselected** in 19.04 seconds. The live test passed all five acceptance cases using real BGE/Qdrant retrieval and OpenAI generation/verification. This does not establish reliability on arbitrary research documents or diagnose the earlier transient failure.

## Slack delivery boundary

`src.delivery.Delivery` is an injectable interface and `preview_payload` builds a previewable payload only after an answer is validated or an unresolved notification exists. Phase 3 does **not** send messages, read Slack credentials, or install Slack infrastructure. Live Slack transport, authentication, channel authorization, retries, and observability are deferred integration work.

## Scope and limitations

PDF text-layer extraction is supported; image-only pages are reported for later OCR. Local Qdrant and SQLite usage assume one application process at a time. Resolver and support-model decisions remain fallible. There is no authenticated multi-user isolation, API, UI, Drive, live Slack transport, n8n, OCR, deployment, or external browsing. See `docs/phase-plan.md`.


Review-fix verification (30 September 2026, Python 3.12 in the review environment): `python -m pytest -q` — **44 passed, 2 skipped**, using installed pinned dependencies and no SDK stub. The two opt-in tests were not run in the review environment; revised-branch live acceptance was subsequently completed successfully on the user's Mac. `python -m compileall -q src tests` also passed.


### Phase 3 review verification — PASS

On 30 September 2026, the user verified `0349843` locally on macOS/Python 3.12.14: **52 default tests passed, 3 skipped**, and the original live Phase 3 test passed (**1 passed, 54 deselected**). Its displayed output showed the expected recovery outcome, participant follow-up with PDF-page citations, and an open unresolved mortality question.

Review fixes record resolver provider/schema failures as error turns without creating unresolved research items, report SQLite failures as clean CLI errors (including JSON), and close connections if schema initialization fails. The strengthened live test checks expected facts, physical page citations, conversation persistence after reopen, scope isolation, and the unresolved record/attempt.

The review environment ran the revised default suite with installed dependencies: **55 passed, 3 skipped**. Compilation also passed. The user subsequently verified review-fix commit `404f8f1` locally on macOS/Python 3.12.14 on 30 September 2026: **55 default tests passed, 3 skipped** in 4.20 seconds; the strengthened live Phase 3 test passed (**1 passed, 57 deselected**) in 22.66 seconds. Live assertions confirmed expected facts, physical-page citations, follow-up resolution, durable conversation state after reopen, scope isolation, and the persisted open unresolved record and initial attempt. Phase 3 is **PASS for this defined synthetic acceptance scope**. Model-based resolution/support remain fallible; authenticated isolation and live Slack transport remain deferred.
