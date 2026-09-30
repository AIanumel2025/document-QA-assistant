# Document QA Assistant — Phase 1

This repository provides the persistent retrieval foundation for a document-grounded research assistant. It extracts approved local PDFs, preserves filename and physical-page provenance, creates tokenizer-bounded BGE embeddings, writes them to local persistent Qdrant storage, and retrieves evidence candidates after a process restart. It does **not** generate answers or validate citations yet.

## Requirements and setup

The implementation targets Python 3.12 and pins the complete package set in `requirements.txt` for reproducibility. Verification on Python 3.12.13 was attempted again on 2026-09-30. Syntax and repository checks passed, but the isolated environment could not download `PyMuPDF==1.24.14` because its package-index proxy rejected the request with HTTP 403. Consequently, dependency-backed tests, the real-model test, and real CLI checks remain blocked and are not claimed as passed here.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

Configuration is loaded centrally from the environment (and `.env`, when present):

| Variable | Default | Purpose |
|---|---|---|
| `APPROVED_SOURCE_DIR` | `data/raw` | Only PDFs beneath this directory are discovered |
| `QDRANT_PATH` | `data/qdrant` | Persistent local Qdrant files and compatibility manifest |
| `QDRANT_COLLECTION` | `research_documents` | Collection name |
| `EMBEDDING_MODEL` | `BAAI/bge-base-en-v1.5` | Passage/query embedding model |
| `CHUNK_SIZE` | `384` | Maximum tokenizer tokens, including title and special tokens |
| `CHUNK_OVERLAP` | `48` | Overlapping body tokens |

The real model is downloaded from Hugging Face on first use. `.env`, source documents, local indexes, caches, and OS artifacts are ignored by Git. Do not place secrets in `.env.example`.

## Index PDFs

Place approved PDFs under `data/raw` (subdirectories are supported), then run:

```bash
python -m src.cli index --source-dir data/raw
```

Each point records a location-derived source identity, SHA-256 document version, filename, title, one-based physical PDF page, chunk position, and text. Point IDs are deterministic UUIDs derived from source identity, version, page, and chunk position. Re-indexing unchanged content upserts the same IDs; after a changed file is successfully embedded and written, its older-version points are removed.

The JSON report distinguishes blank pages, image-only pages needing OCR, parsing failures, and indexing failures. A document without extractable text is a failure, not a success. OCR is outside Phase 1.

## Search persistent storage

```bash
python -m src.cli search "What was the reported outcome?" --top-k 5
```

The command reopens the same configured Qdrant path and returns evidence candidates with point ID, similarity score, text, filename, physical page, source identity, and document version. These results are **not** generated answers. Empty and configuration-incompatible indexes produce explicit errors.

BGE's retrieval instruction is applied to queries only. Document inputs contain title context but no query instruction. One model instance is reused by each CLI process.

## Tests

```bash
pytest -q
```

The fast suite uses explicitly fake deterministic embeddings while exercising real PDF parsing and local Qdrant persistence. It does not instantiate or download BGE. It covers short-text provenance, mixed readable/scanned PDFs, physical page numbers, token limits, uninstructed passage inputs, location-specific point IDs, idempotence, changed-file cleanup, close/reopen retrieval fields, source-root enforcement, visible PDF failures, and deliberately unimplemented evaluation.

For a real BGE smoke test (downloads the model), run:

```bash
RUN_REAL_MODEL_TEST=1 pytest -q -m real_model
```

## Scope

Phase 1 intentionally does not add an API, UI, Slack, Drive, n8n, cloud deployment, answer generation, citation validation, or research synthesis. See `docs/phase-plan.md` for completed and future work.
