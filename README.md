# Document QA Assistant

**Turn approved documents into answers your team can trace back to the source.**

Ask questions in plain language about an approved PDF collection. The assistant retrieves relevant passages, checks generated claims, and returns answers with document names and physical PDF page citations. When the evidence is insufficient, it abstains.

Built and verified as a **local, single-owner pilot**, it includes a browser interface, authenticated API, Google Drive ingestion, persistent conversations, and Docker packaging.

## Demo
▶️ [Watch the walkthrough on Loom](https://www.loom.com/share/82dfae4ba484436c9b1ee17b31dd88e8)

## Business value

Help people spend less time finding information and more time using it:

- **Find documented answers:** search an approved collection through natural-language questions.
- **Verify the source:** follow document and page citations back to the evidence.
- **Support onboarding and recurring enquiries:** make policies, manuals, and project knowledge easier to access.
- **Expose knowledge gaps:** retain unanswered conversation questions for review and retry.
- **Fit existing workflows:** interact through the browser or integrate through the API.

These are intended benefits; time savings and ROI should be measured in each client pilot.

## Key capabilities

- **Approved PDF ingestion:** direct PDFs from one configured Google Drive folder, or explicit local CLI indexing.
- **Grounded responses:** quotation and citation validation plus a separate model-based claim-support check.
- **Conversation support:** follow-up resolution, saved history, and clarification for ambiguous references.
- **Unresolved-question tracking:** persistent records and retries against the current index.
- **Local operations:** one authenticated owner, persistent storage, handled document-update recovery, and tested backup/restore.

## Where it can be adapted

| Organisation | Potential application |
|---|---|
| Companies and professional-service firms | Policies, onboarding, internal procedures, and project guidance |
| Engineering and construction consultancies | Specifications, technical reports, and approved project documents |
| Facilities management and service businesses | Operating procedures, service requirements, and manuals |
| Law firms | Source-linked research within an approved document collection, with professional review |
| Research and training organisations | Study findings, course materials, and reference documents |

These are adaptation opportunities, not completed industry products. Each needs suitable documents, domain-specific evaluation, and access controls. Legal use additionally requires confidentiality, matter-isolation, and professional-review arrangements.

**Start with one document collection and one recurring workflow:** define the questions, test answers against known sources, and measure lookup time and review effort before expanding.

## Verified in practice

The live pilot ingested a research paper from Google Drive and returned a user-verified **10%–20% GDP** answer with a **PDF page 1** citation. It abstained on an unsupported question.

Docker build/startup, container recreation persistence, backup/restore, and an authenticated API answer against the restored service were exercised. At revision `8e9fa0b`, the local regression suite reported **74 passed, 5 opt-in skips**; the separate live API check passed.

The index supports multiple PDFs, but broader multi-PDF live acceptance remains outstanding.

## Get started

You need Docker Compose, an OpenAI API key with available API credit, a strong owner bearer token, and—for Drive ingestion—a service account with the Drive API enabled and Viewer access to the approved folder.

1. Follow the [configuration and Docker startup guide](docs/usage-guide.md#configure-and-start). Existing `.env` settings are preserved.
2. Open [the local browser interface](http://127.0.0.1:8000/), enter your bearer token, and select **Connect**.
3. Select **Ingest approved folder**, ask a question, and check the cited page.

The guide also covers [API access](docs/usage-guide.md#google-drive-connection-browser-and-api), [CLI commands](docs/usage-guide.md#commands), [backup and restore](docs/usage-guide.md#consistent-backup-and-restore-required-downtime), and [testing](docs/usage-guide.md#testing).

**Stack:** Python 3.12 · FastAPI · BGE embeddings · Qdrant · SQLite · PyMuPDF · OpenAI · Docker Compose.

## Scope and limitations

- **Local, single-owner pilot:** public hosting, TLS, employee permissions, and matter-level isolation are not implemented.
- **External model processing:** selected evidence and conversation context are sent to the configured OpenAI API. The system is not fully offline; assess this before using confidential material.
- **Fallible model checks:** citations and validation constrain answers but do not guarantee correctness.
- **PDF text layers only:** OCR, native Google Docs conversion, recursive Drive ingestion, automatic remote deletion, and live Slack delivery are not implemented.
- **One process owns storage:** stop the API before CLI maintenance or backup against the same storage. Crash consistency and failed rollback can require operator recovery.

See the [operations and verification guide](docs/usage-guide.md) and [phase plan](docs/phase-plan.md) for details.
