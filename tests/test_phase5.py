from pathlib import Path
import fitz
import pytest
from src.config import Settings
from src.drive import DriveFile, DriveIngestor, PDF_MIME
from src.index import PersistentIndex
from test_phase1 import FakeEmbedder

class Drive:
    def __init__(self, content): self.content = content
    def list_page(self, folder_id, token):
        return [DriveFile("paper", "paper.pdf", PDF_MIME, len(self.content), md5_checksum=str(len(self.content)))], None
    def download(self, file_id, destination, max_bytes):
        destination.write(self.content); return len(self.content)

def make_pdf(text):
    document = fitz.open(); page = document.new_page(); page.insert_text((72, 72), text)
    content = document.tobytes(); document.close(); return content

@pytest.fixture
def recovery(tmp_path):
    drive_dir = tmp_path / "drive"; drive_dir.mkdir()
    settings = Settings(drive_dir, tmp_path / "qdrant", "docs", "fake-test-embeddings", 24, 4)
    index = PersistentIndex(settings, FakeEmbedder())
    ingestor = DriveIngestor(Drive(make_pdf("old usable evidence")), "folder", drive_dir, 1_000_000)
    assert ingestor.sync(index).indexed == 1
    yield ingestor, index, drive_dir
    index.close()

@pytest.mark.parametrize("failure_point", ["embedding", "upsert", "cleanup"])
def test_replacement_failures_keep_pdf_metadata_and_searchable_version(recovery, monkeypatch, failure_point):
    ingestor, index, directory = recovery
    old_pdf = (directory / "paper.pdf").read_bytes()
    old_manifest = (directory / ".drive-sources.json").read_text()
    old_records, _ = index.client.scroll("docs", limit=100, with_payload=True)
    old_versions = {record.payload["document_version"] for record in old_records}
    ingestor.adapter.content = make_pdf("new replacement evidence with different length")
    if failure_point == "embedding":
        monkeypatch.setattr(index.embedder, "encode_documents", lambda texts: (_ for _ in ()).throw(RuntimeError("injected")))
    elif failure_point == "upsert":
        original = index.client.upsert; calls = 0
        def fail_after_write(*args, **kwargs):
            nonlocal calls; calls += 1; result = original(*args, **kwargs)
            if calls == 1: raise RuntimeError("injected")
            return result
        monkeypatch.setattr(index.client, "upsert", fail_after_write)
    else:
        original = index.client.delete; calls = 0
        def fail_cleanup(*args, **kwargs):
            nonlocal calls; calls += 1
            if calls == 1: raise RuntimeError("injected")
            return original(*args, **kwargs)
        monkeypatch.setattr(index.client, "delete", fail_cleanup)
    report = ingestor.sync(index)
    assert report.failures and report.indexed == 0
    assert (directory / "paper.pdf").read_bytes() == old_pdf
    assert (directory / ".drive-sources.json").read_text() == old_manifest
    records, _ = index.client.scroll("docs", limit=100, with_payload=True)
    assert {record.payload["document_version"] for record in records} == old_versions

def test_container_configuration_is_local_single_worker_and_excludes_secrets():
    dockerfile = Path("Dockerfile").read_text(); compose = Path("compose.yaml").read_text(); ignored = Path(".dockerignore").read_text()
    assert "FROM python:3.12-slim" in dockerfile and '\"--workers\", \"1\"' in dockerfile and "USER app" in dockerfile
    assert '\"127.0.0.1:8000:8000\"' in compose and ":ro" in compose
    for value in [".env", "**/*.pdf", "**/*.sqlite*", "**/qdrant", "**/.cache"]: assert value in ignored
