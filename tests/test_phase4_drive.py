import json
from pathlib import Path

import fitz

from src.drive import DriveFile, DriveIngestor, PDF_MIME, safe_filename
from src.ingest import parse_pdf


def pdf_bytes(text="approved evidence"):
    document = fitz.open(); page = document.new_page(); page.insert_text((72, 72), text)
    value = document.tobytes(); document.close(); return value


class FakeDrive:
    def __init__(self, pages, content, failures=()):
        self.pages, self.content, self.failures, self.tokens = pages, content, set(failures), []
    def list_page(self, folder_id, page_token):
        assert folder_id == "approved-only"; self.tokens.append(page_token)
        index = int(page_token or 0); next_token = str(index + 1) if index + 1 < len(self.pages) else None
        return self.pages[index], next_token
    def download(self, file_id, destination, max_bytes):
        if file_id in self.failures: raise OSError("private provider detail")
        data = self.content[file_id]
        if len(data) > max_bytes: raise ValueError("too large")
        destination.write(data); return len(data)


def test_pagination_unsafe_names_unsupported_and_partial_failures(tmp_path):
    good = DriveFile("stable/id", "../../unsafe <report>.pdf", PDF_MIME, len(pdf_bytes()), md5_checksum="a")
    unsupported = DriveFile("sheet", "sheet", "application/vnd.google-apps.spreadsheet", 0)
    failed = DriveFile("failed", "failed.pdf", PDF_MIME, 20, md5_checksum="b")
    adapter = FakeDrive([[good], [unsupported, failed]], {good.id: pdf_bytes(), failed.id: pdf_bytes()}, ["failed"])
    report = DriveIngestor(adapter, "approved-only", tmp_path, 1_000_000).sync()
    assert adapter.tokens == [None, "1"] and report.listed == 3 and report.downloaded == 1
    assert len(report.unsupported) == 1 and len(report.failures) == 1
    assert (tmp_path / safe_filename(good.id)).exists()
    assert not (tmp_path / "unsafe <report>.pdf").exists()


def test_size_is_bounded_before_and_during_download(tmp_path):
    declared = DriveFile("huge", "huge.pdf", PDF_MIME, 101)
    streaming = DriveFile("stream", "stream.pdf", PDF_MIME, 0)
    adapter = FakeDrive([[declared, streaming]], {"stream": b"x" * 101})
    report = DriveIngestor(adapter, "approved-only", tmp_path, 100).sync()
    assert report.downloaded == 0 and len(report.failures) == 2
    assert not list(tmp_path.glob("*.pdf"))


def test_stable_identity_across_rename_and_failed_replacement_preserves_file(tmp_path):
    first = DriveFile("same-id", "old.pdf", PDF_MIME, len(pdf_bytes("old")), md5_checksum="old")
    adapter = FakeDrive([[first]], {"same-id": pdf_bytes("old")})
    ingestor = DriveIngestor(adapter, "approved-only", tmp_path, 1_000_000)
    assert ingestor.sync().downloaded == 1
    path = tmp_path / "same-id.pdf"; old_bytes = path.read_bytes()
    renamed = DriveFile("same-id", "new.pdf", PDF_MIME, 10, md5_checksum="new")
    adapter.pages = [[renamed]]; adapter.failures.add("same-id")
    report = ingestor.sync()
    assert report.failures and path.read_bytes() == old_bytes
    manifest = json.loads((tmp_path / ".drive-sources.json").read_text())
    assert manifest["same-id.pdf"]["source_identity"] == "drive:same-id"
    parsed = parse_pdf(path, tmp_path)
    assert parsed.pages[0].source_identity == "drive:same-id"
    assert parsed.pages[0].source_file == "old.pdf"


def test_missing_remote_source_is_reported_not_deleted(tmp_path):
    item = DriveFile("id", "kept.pdf", PDF_MIME, len(pdf_bytes()), md5_checksum="x")
    adapter = FakeDrive([[item]], {"id": pdf_bytes()}); ingestor = DriveIngestor(adapter, "approved-only", tmp_path, 1_000_000)
    ingestor.sync(); adapter.pages = [[]]
    report = ingestor.sync()
    assert report.removed_or_inaccessible[0]["file"] == "kept.pdf"
    assert (tmp_path / "id.pdf").exists()
