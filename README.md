# Document QA Assistant — Phase 2

This project indexes approved local PDFs in persistent Qdrant storage and answers questions **only** through retrieved document evidence. Phase 2 adds structured generation, application-resolved physical-page citations, a separate support check, evidence-based abstention, and labelled acceptance evaluation. It does not browse or fall back to external knowledge.

## Setup and configuration

Python 3.12 is the supported runtime.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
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
RUN_LIVE_PHASE2_TEST=1 OPENAI_API_KEY=... PYTHONPATH=. python -m pytest -q -m live_phase2
```

Default tests use fake embedding/model adapters and make no downloads or paid calls. They test software policy behaviour, not live answer quality. The Phase 2 live test creates synthetic PDFs and exercises actual BGE retrieval plus actual generation and verification for three known questions, one unsupported question, and a contrasting comparison. It is deliberately opt-in and paid.

Current environment result (30 September 2026): implementation and deterministic tests were added, but this container's package proxy returned HTTP 403, so dependencies and live acceptance could not be run here. Phase 1's previously recorded macOS result remains 8 passed plus the real BGE/Qdrant smoke test. Phase 2 remains **PARTIAL**, not PASS, until the default suite and the opt-in live acceptance suite genuinely pass in a configured environment.

## Scope and limitations

PDF text-layer extraction is supported; image-only pages are reported for later OCR. Local Qdrant assumes one process at a time. No API, UI, Drive, Slack, n8n, OCR, deployment, conversation storage, or external browsing is included. See `docs/phase-plan.md`.
