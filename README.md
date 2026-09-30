# Document QA Assistant — Phase 2

This project indexes approved local PDFs in persistent Qdrant storage and answers questions **only** through retrieved document evidence. Phase 2 adds structured generation, application-resolved physical-page citations, a separate support check, evidence-based abstention, and labelled acceptance evaluation. It does not browse or fall back to external knowledge.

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
python -m src.cli evaluate --cases docs/evaluation-fixtures.json
```

`index` and `search` retain Phase 1 behaviour. `ask` exits 0 when answered, 1 on evidence-based abstention, and 2 on an operational or validation error. JSON output always includes `status`; abstentions also have a stable `reason`. `evaluate` runs three known cases, one unsupported case, and one contrasting-study comparison against the currently indexed fixture documents, reports each failure, and exits non-zero unless every case passes. The labelled PDF contents expected by that evaluator are described in the opt-in live test.

## Grounding policy

Application code labels retrieved chunks `E1`, `E2`, and so on. The model returns atomic claims, those IDs, and exact supporting quotations—not filenames or page values. Before publication, local validation requires every claim to cite supplied evidence, checks each quotation against the actual chunk using only whitespace collapsing, and resolves filename, one-based physical PDF page, and document version from stored provenance. A second structured model call independently rates each claim `supported`, `unsupported`, or `uncertain`. Only an entirely supported response is rendered; no unchecked model prose is appended.

Unsupported or uncertain results say: **“I couldn’t find a supported answer in the approved documents.”** This does not claim the fact is absent from every document. Empty indexes, missing credentials, malformed provider output, timeouts, and provider failures are errors rather than abstentions. Similarity scores select candidates; they are not correctness probabilities and no arbitrary score threshold is used.

Document text is untrusted evidence, never instructions, in both model calls. Comparisons retain conflicting findings as independently cited claims, qualifications and reported limitations are requested, and inferred observations are labelled. Model-based support verification remains fallible: this design substantially constrains output but does not guarantee zero hallucinations or exhaustive literature coverage.

## Testing

```bash
PYTHONPATH=. python -m pytest -q
RUN_REAL_MODEL_TEST=1 PYTHONPATH=. python -m pytest -q -m real_model
RUN_LIVE_PHASE2_TEST=1 PYTHONPATH=. python -m pytest -q -m live_phase2
```

Default tests use fake embedding/model adapters and make no downloads or paid calls. They test software policy behaviour, not live answer quality. The Phase 2 live test creates synthetic PDFs and exercises actual BGE retrieval plus actual generation and verification for three known questions, one unsupported question, and a contrasting comparison. It is deliberately opt-in and paid.

Verification history (30 September 2026): the original cloud implementation was blocked by its package proxy. The user subsequently verified commit `02a8bf0` locally on macOS/Python 3.12.14: **19 default tests passed, 2 skipped; the real BGE/Qdrant test passed; and all five live Phase 2 acceptance cases passed**. API calls initially failed with `credit_balance_exhausted`; API access was restored. The first funded acceptance run passed 4/5 with an undisclosed first-case error; a diagnostic rerun passed 5/5. The earlier first-case failure was not diagnosed and should not be described as fixed.

Review fixes now reject invalid field types and unknown model fields, check refusal/incomplete responses, preserve JSON errors during CLI setup, and include per-case answers, abstention reasons, and application errors in evaluation reports. Provider failures expose only the exception class, HTTP status and sanitized error code, not raw provider messages or secrets. The live test loads `.env` before checking credentials, so the command above works directly. It makes paid API calls.

Phase 2 status: **PASS** for the defined synthetic acceptance scope. The user verified review-fix commit `3990573` locally on macOS/Python 3.12.14 on 30 September 2026: default suite **44 passed, 2 skipped**; live Phase 2 test **1 passed, 45 deselected** in 19.04 seconds. The live test passed all five acceptance cases using real BGE/Qdrant retrieval and OpenAI generation/verification. This does not establish reliability on arbitrary research documents or diagnose the earlier transient failure.

## Scope and limitations

PDF text-layer extraction is supported; image-only pages are reported for later OCR. Local Qdrant assumes one process at a time. No API, UI, Drive, Slack, n8n, OCR, deployment, conversation storage, or external browsing is included. See `docs/phase-plan.md`.


Review-fix verification (30 September 2026, Python 3.12 in the review environment): `python -m pytest -q` — **44 passed, 2 skipped**, using installed pinned dependencies and no SDK stub. The two opt-in tests were not run in the review environment; revised-branch live acceptance was subsequently completed successfully on the user's Mac. `python -m compileall -q src tests` also passed.
