"""Bounded ingestion from exactly one server-approved Google Drive folder."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import io
import json
import logging
import os
from pathlib import Path
import re
import tempfile
from typing import Protocol, TYPE_CHECKING

from .ingest import parse_pdf
from .recovery import RecoveryRequiredError
if TYPE_CHECKING:
    from .index import PersistentIndex

PDF_MIME = "application/pdf"
logger = logging.getLogger("document_qa.drive")


@dataclass(frozen=True)
class DriveFile:
    id: str
    name: str
    mime_type: str
    size: int
    modified_time: str = ""
    md5_checksum: str = ""


class DriveAdapter(Protocol):
    def list_page(self, folder_id: str, page_token: str | None) -> tuple[list[DriveFile], str | None]: ...
    def download(self, file_id: str, destination: io.BufferedWriter, max_bytes: int) -> int: ...


class GoogleDriveAdapter:
    """Service-account adapter using only Drive's read-only scope."""

    def __init__(self, credentials_file: Path):
        from google.oauth2.service_account import Credentials
        from googleapiclient.discovery import build
        credentials = Credentials.from_service_account_file(
            str(credentials_file), scopes=["https://www.googleapis.com/auth/drive.readonly"]
        )
        self.service = build("drive", "v3", credentials=credentials, cache_discovery=False)

    def list_page(self, folder_id: str, page_token: str | None) -> tuple[list[DriveFile], str | None]:
        response = self.service.files().list(
            q=f"'{folder_id}' in parents and trashed=false", pageToken=page_token, pageSize=100,
            fields="nextPageToken,files(id,name,mimeType,size,modifiedTime,md5Checksum)",
            spaces="drive", orderBy="name",
        ).execute()
        files = [DriveFile(item["id"], item["name"], item["mimeType"], int(item.get("size", 0)),
                           item.get("modifiedTime", ""), item.get("md5Checksum", ""))
                 for item in response.get("files", [])]
        return files, response.get("nextPageToken")

    def download(self, file_id: str, destination: io.BufferedWriter, max_bytes: int) -> int:
        from googleapiclient.http import MediaIoBaseDownload
        request = self.service.files().get_media(fileId=file_id)
        downloader = MediaIoBaseDownload(destination, request, chunksize=min(max_bytes + 1, 1024 * 1024))
        done = False
        while not done:
            status, done = downloader.next_chunk()
            if status and status.resumable_progress > max_bytes:
                raise ValueError("download exceeds configured size limit")
        size = destination.tell()
        if size > max_bytes:
            raise ValueError("download exceeds configured size limit")
        return size


def safe_filename(file_id: str) -> str:
    """Create a stable local name from opaque Drive identity, never the remote name."""
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", file_id).strip("._")
    if not safe:
        raise ValueError("Drive file has an unsafe empty identity")
    return f"{safe[:160]}.pdf"


@dataclass
class DriveIngestionReport:
    listed: int = 0
    downloaded: int = 0
    unchanged: int = 0
    unsupported: list[dict[str, str]] = field(default_factory=list)
    failures: list[dict[str, str]] = field(default_factory=list)
    indexed: int = 0
    points_written: int = 0
    removed_or_inaccessible: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class DriveIngestor:
    def __init__(self, adapter: DriveAdapter, folder_id: str, directory: Path, max_bytes: int):
        if not folder_id.strip():
            raise ValueError("GOOGLE_DRIVE_FOLDER_ID is not configured")
        self.adapter, self.folder_id, self.directory, self.max_bytes = adapter, folder_id, directory, max_bytes

    @property
    def manifest_path(self) -> Path:
        return self.directory / ".drive-sources.json"

    def _load_manifest(self) -> dict[str, dict[str, str]]:
        try:
            value = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            return value if isinstance(value, dict) else {}
        except (FileNotFoundError, ValueError):
            return {}

    def sync(self, index: "PersistentIndex | None" = None) -> DriveIngestionReport:
        self.directory.mkdir(parents=True, exist_ok=True)
        report, files, token = DriveIngestionReport(), [], None
        while True:
            page, token = self.adapter.list_page(self.folder_id, token)
            files.extend(page)
            if not token:
                break
        report.listed = len(files)
        old = self._load_manifest()
        current: dict[str, dict[str, str]] = dict(old)
        seen_ids: set[str] = set()
        for item in files:
            seen_ids.add(item.id)
            if item.mime_type != PDF_MIME:
                report.unsupported.append({"file": item.name, "reason": "only direct PDF files are supported"})
                continue
            local_name = safe_filename(item.id)
            destination = self.directory / local_name
            metadata = {"source_identity": f"drive:{item.id}", "source_file": item.name,
                        "modified_time": item.modified_time, "md5_checksum": item.md5_checksum}
            current[local_name] = metadata
            prior = old.get(local_name, {})
            if destination.exists() and item.md5_checksum and prior.get("md5_checksum") == item.md5_checksum:
                report.unchanged += 1
                continue
            if item.size and item.size > self.max_bytes:
                report.failures.append({"file": item.name, "error": "file exceeds configured size limit"})
                if prior:
                    current[local_name] = prior
                continue
            temp_path = None
            try:
                with tempfile.NamedTemporaryFile("w+b", dir=self.directory, prefix=".download-", delete=False) as temp:
                    temp_path = Path(temp.name)
                    count = self.adapter.download(item.id, temp, self.max_bytes)
                    temp.flush(); os.fsync(temp.fileno())
                if count > self.max_bytes:
                    raise ValueError("download exceeds configured size limit")
                validation = parse_pdf(temp_path, self.directory, metadata)
                if not validation.succeeded:
                    raise ValueError(validation.error or "invalid PDF")
                def publish() -> None:
                    backup = destination.with_suffix(".pdf.rollback")
                    if destination.exists():
                        os.replace(destination, backup)
                    try:
                        os.replace(temp_path, destination)
                        current[local_name] = metadata
                        self._write_manifest(current)
                    except Exception:
                        try:
                            if destination.exists():
                                destination.unlink()
                            if backup.exists():
                                os.replace(backup, destination)
                            if prior:
                                current[local_name] = prior
                            else:
                                current.pop(local_name, None)
                            self._write_manifest(current)
                        except Exception as rollback_error:
                            raise RecoveryRequiredError(
                                "filesystem rollback failed; restore a consistent backup"
                            ) from rollback_error
                        raise
                    # Publication is committed. Housekeeping must not roll back only
                    # the index after the new PDF and metadata have become active.
                    try:
                        backup.unlink(missing_ok=True)
                    except OSError:
                        logger.warning("replacement committed; rollback-file cleanup deferred")
                if index is None:
                    publish()
                else:
                    report.points_written += index.replace_document(temp_path, self.directory, metadata, publish)
                    report.indexed += 1
                report.downloaded += 1
            except RecoveryRequiredError:
                report.failures.append({
                    "file": item.name,
                    "code": "recovery_required",
                    "error": "replacement rollback failed; stop ingestion and restore a consistent backup",
                })
                # Do not continue or rewrite metadata after failed recovery.
                return report
            except Exception as exc:
                report.failures.append({"file": item.name, "error": f"ingestion failed: {type(exc).__name__}"})
                if prior:
                    current[local_name] = prior
                else:
                    current.pop(local_name, None)
            finally:
                if temp_path and temp_path.exists():
                    try:
                        temp_path.unlink()
                    except OSError:
                        logger.warning("temporary-download cleanup deferred")
        for local_name, metadata in old.items():
            identity = metadata.get("source_identity", "")
            if identity.startswith("drive:") and identity[6:] not in seen_ids:
                report.removed_or_inaccessible.append({"file": metadata.get("source_file", local_name),
                                                       "reason": "not returned by approved folder listing; retained in index"})
                current.setdefault(local_name, metadata)
        self._write_manifest(current)
        return report

    def _write_manifest(self, current: dict[str, dict[str, str]]) -> None:
        temporary = self.manifest_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        with temporary.open("r+") as stream:
            os.fsync(stream.fileno())
        os.replace(temporary, self.manifest_path)
