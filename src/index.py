"""Persistent local Qdrant indexing."""

from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Callable

from qdrant_client import QdrantClient
from qdrant_client.http import models

from .recovery import RecoveryRequiredError
from .config import Settings
from .embed import EmbeddingModel, chunk_page
from .ingest import discover_pdfs, parse_pdf


@dataclass
class IndexReport:
    files_discovered: int = 0
    files_indexed: int = 0
    points_written: int = 0
    failures: list[dict[str, str]] = field(default_factory=list)
    diagnostics: list[dict] = field(default_factory=list)

    @property
    def partial(self) -> bool:
        return bool(self.failures) and self.files_indexed > 0


class PersistentIndex:
    def __init__(self, settings: Settings, embedder: EmbeddingModel | None = None):
        self.settings = settings.validate()
        self.embedder = embedder or EmbeddingModel(settings.embedding_model)
        settings.qdrant_path.mkdir(parents=True, exist_ok=True)
        self._validate_manifest()
        self.client = QdrantClient(path=str(settings.qdrant_path))
        self._ensure_collection()

    @property
    def _manifest_path(self) -> Path:
        return self.settings.qdrant_path / "index_manifest.json"

    def _configuration(self) -> dict:
        return {
            "collection": self.settings.collection_name,
            "embedding_model": self.settings.embedding_model,
            "vector_size": self.embedder.dimension,
            "chunk_size": self.settings.chunk_size,
            "chunk_overlap": self.settings.chunk_overlap,
        }

    def _validate_manifest(self) -> None:
        expected = self._configuration()
        if self._manifest_path.exists():
            actual = json.loads(self._manifest_path.read_text(encoding="utf-8"))
            if actual != expected:
                raise RuntimeError(
                    "Persistent index configuration is incompatible. "
                    f"Expected {expected}, found {actual}. Use a different QDRANT_PATH or rebuild the index."
                )
        else:
            self._manifest_path.write_text(json.dumps(expected, indent=2) + "\n", encoding="utf-8")

    def _ensure_collection(self) -> None:
        if not self.client.collection_exists(self.settings.collection_name):
            self.client.create_collection(
                collection_name=self.settings.collection_name,
                vectors_config=models.VectorParams(size=self.embedder.dimension, distance=models.Distance.COSINE),
            )
            self.client.create_payload_index(
                collection_name=self.settings.collection_name,
                field_name="source_identity",
                field_schema=models.PayloadSchemaType.KEYWORD,
            )

    def close(self) -> None:
        self.client.close()

    def index_directory(self, source_dir: Path | None = None) -> IndexReport:
        report = IndexReport()
        approved_dir = (source_dir or self.settings.source_dir).resolve()
        pdfs = discover_pdfs(approved_dir)
        report.files_discovered = len(pdfs)
        for pdf_path in pdfs:
            ingestion = parse_pdf(pdf_path, approved_dir)
            report.diagnostics.append(ingestion.diagnostic())
            if not ingestion.succeeded:
                report.failures.append({"file": str(pdf_path), "error": ingestion.error or "unknown error"})
                continue
            try:
                chunks = [
                    chunk
                    for page in ingestion.pages
                    for chunk in chunk_page(page, self.embedder.tokenizer, self.settings.chunk_size, self.settings.chunk_overlap)
                ]
                if not chunks:
                    raise RuntimeError("no non-empty chunks produced")
                vectors = self.embedder.encode_documents([chunk.embedding_input for chunk in chunks])
                points = [
                    models.PointStruct(id=chunk.point_id, vector=vector.tolist(), payload=chunk.payload)
                    for chunk, vector in zip(chunks, vectors)
                ]
                self.client.upsert(self.settings.collection_name, points=points, wait=True)
                identity = ingestion.pages[0].source_identity
                version = ingestion.pages[0].document_version
                self.client.delete(
                    self.settings.collection_name,
                    points_selector=models.FilterSelector(filter=models.Filter(
                        must=[models.FieldCondition(key="source_identity", match=models.MatchValue(value=identity))],
                        must_not=[models.FieldCondition(key="document_version", match=models.MatchValue(value=version))],
                    )),
                    wait=True,
                )
                report.files_indexed += 1
                report.points_written += len(points)
            except Exception as exc:
                report.failures.append({"file": str(pdf_path), "error": f"indexing failed: {exc}"})
        return report

    def replace_document(self, candidate: Path, approved_dir: Path, metadata: dict[str, str],
                         publish: Callable[[], None]) -> int:
        """Publish one replacement, restoring the prior searchable version on failure.

        The caller holds the application's storage lock.  Embedding completes before
        Qdrant is touched.  Existing points (including vectors) are retained in memory
        until Qdrant cleanup and the filesystem/manifest publication both succeed.
        """
        ingestion = parse_pdf(candidate, approved_dir, metadata)
        if not ingestion.succeeded:
            raise RuntimeError(ingestion.error or "invalid PDF")
        chunks = [chunk for page in ingestion.pages for chunk in chunk_page(
            page, self.embedder.tokenizer, self.settings.chunk_size, self.settings.chunk_overlap)]
        if not chunks:
            raise RuntimeError("no non-empty chunks produced")
        vectors = self.embedder.encode_documents([chunk.embedding_input for chunk in chunks])
        new_points = [models.PointStruct(id=chunk.point_id, vector=vector.tolist(), payload=chunk.payload)
                      for chunk, vector in zip(chunks, vectors)]
        identity, version = ingestion.pages[0].source_identity, ingestion.pages[0].document_version
        identity_filter = models.Filter(must=[models.FieldCondition(
            key="source_identity", match=models.MatchValue(value=identity))])
        old_records, offset = [], None
        while True:
            records, offset = self.client.scroll(self.settings.collection_name, scroll_filter=identity_filter,
                                                  limit=100, offset=offset, with_payload=True, with_vectors=True)
            old_records.extend(records)
            if offset is None:
                break

        def restore() -> None:
            self.client.delete(self.settings.collection_name,
                               points_selector=models.FilterSelector(filter=models.Filter(must=[
                                   models.FieldCondition(key="source_identity", match=models.MatchValue(value=identity)),
                                   models.FieldCondition(key="document_version", match=models.MatchValue(value=version)),
                               ])), wait=True)
            if old_records:
                self.client.upsert(self.settings.collection_name, points=[models.PointStruct(
                    id=record.id, vector=record.vector, payload=record.payload) for record in old_records], wait=True)

        try:
            self.client.upsert(self.settings.collection_name, points=new_points, wait=True)
            self.client.delete(self.settings.collection_name,
                               points_selector=models.FilterSelector(filter=models.Filter(
                                   must=[models.FieldCondition(key="source_identity", match=models.MatchValue(value=identity))],
                                   must_not=[models.FieldCondition(key="document_version", match=models.MatchValue(value=version))])),
                               wait=True)
            publish()
        except Exception:
            try:
                restore()
            except Exception as rollback_error:
                raise RecoveryRequiredError("replacement failed and index rollback also failed; restore from backup") from rollback_error
            raise
        return len(new_points)

    def point_count(self) -> int:
        return self.client.count(self.settings.collection_name, exact=True).count
