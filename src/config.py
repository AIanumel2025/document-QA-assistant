"""Central, environment-backed application configuration."""

from dataclasses import dataclass
from pathlib import Path
import os

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    source_dir: Path
    qdrant_path: Path
    collection_name: str
    embedding_model: str
    chunk_size: int
    chunk_overlap: int

    def validate(self) -> "Settings":
        if self.chunk_size < 8:
            raise ValueError("CHUNK_SIZE must be at least 8 tokens")
        if self.chunk_overlap < 0 or self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be non-negative and smaller than CHUNK_SIZE")
        if not self.collection_name.strip():
            raise ValueError("QDRANT_COLLECTION must not be empty")
        return self


def get_settings(env_file: Path | None = None) -> Settings:
    """Load settings without logging environment values or secrets."""
    load_dotenv(dotenv_path=env_file, override=False)
    return Settings(
        source_dir=Path(os.getenv("APPROVED_SOURCE_DIR", "data/raw")).resolve(),
        qdrant_path=Path(os.getenv("QDRANT_PATH", "data/qdrant")).resolve(),
        collection_name=os.getenv("QDRANT_COLLECTION", "research_documents"),
        embedding_model=os.getenv("EMBEDDING_MODEL", "BAAI/bge-base-en-v1.5"),
        chunk_size=int(os.getenv("CHUNK_SIZE", "384")),
        chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "48")),
    ).validate()
