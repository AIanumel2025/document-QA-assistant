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
            result = original(*args, **kwargs)
            if calls == 1: raise RuntimeError("injected")
            return result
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


def active_state(index, directory):
    import json
    import hashlib
    pdf = (directory / "paper.pdf").read_bytes()
    metadata = json.loads((directory / ".drive-sources.json").read_text())
    records, _ = index.client.scroll("docs", limit=100, with_payload=True)
    versions = {r.payload["document_version"] for r in records}
    assert versions == {hashlib.sha256(pdf).hexdigest()}
    return pdf, metadata, {r.id for r in records}


@pytest.mark.parametrize("failure_point", ["pdf_publication", "manifest_publication"])
def test_publication_failure_restores_whole_active_state(recovery, monkeypatch, failure_point):
    import src.drive as drive_module
    ingestor, index, directory = recovery
    before = active_state(index, directory)
    ingestor.adapter.content = make_pdf("new replacement with a different result")
    if failure_point == "pdf_publication":
        original = drive_module.os.replace
        def fail_candidate(source, destination):
            if Path(source).name.startswith(".download-") and Path(destination).name == "paper.pdf":
                raise OSError("private detail")
            return original(source, destination)
        monkeypatch.setattr(drive_module.os, "replace", fail_candidate)
    else:
        original = ingestor._write_manifest
        calls = 0
        def fail_once(current):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise OSError("private detail")
            return original(current)
        monkeypatch.setattr(ingestor, "_write_manifest", fail_once)
    report = ingestor.sync(index)
    assert report.failures and report.indexed == 0
    assert active_state(index, directory) == before


def test_post_commit_cleanup_failure_keeps_new_pdf_manifest_and_index(recovery, monkeypatch):
    ingestor, index, directory = recovery
    before = active_state(index, directory)
    ingestor.adapter.content = make_pdf("new replacement with a different result")
    original = Path.unlink
    def fail_rollback_cleanup(path, *args, **kwargs):
        if path.name.endswith(".rollback"):
            raise OSError("cleanup unavailable")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "unlink", fail_rollback_cleanup)
    report = ingestor.sync(index)
    assert report.indexed == 1 and not report.failures
    assert active_state(index, directory) != before


@pytest.mark.parametrize("failure_point", ["index_rollback", "filesystem_rollback"])
def test_failed_rollback_exposes_recovery_code_without_manifest_rewrite(recovery, monkeypatch, failure_point):
    ingestor, index, directory = recovery
    old_manifest = (directory / ".drive-sources.json").read_bytes()
    ingestor.adapter.content = make_pdf("new replacement with a different result")
    calls = 0
    if failure_point == "index_rollback":
        original = index.client.upsert
        def fail_upsert(*args, **kwargs):
            original(*args, **kwargs)
            raise RuntimeError("secret provider detail")
        monkeypatch.setattr(index.client, "upsert", fail_upsert)
    else:
        def fail_manifest(current):
            nonlocal calls
            calls += 1
            raise OSError("secret filesystem detail")
        monkeypatch.setattr(ingestor, "_write_manifest", fail_manifest)
    report = ingestor.sync(index)
    assert report.failures[0]["code"] == "recovery_required"
    assert "restore a consistent backup" in report.failures[0]["error"]
    assert "secret" not in str(report.to_dict())
    assert (directory / ".drive-sources.json").read_bytes() == old_manifest
    if failure_point == "filesystem_rollback":
        assert calls == 2  # Publication plus recovery, no final manifest write.
