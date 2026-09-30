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
    openai_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_timeout: float = 30.0
    llm_max_output_tokens: int = 1200
    conversation_db_path: Path = Path("data/conversations.sqlite3")
    api_bearer_token: str = ""
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    api_max_question_chars: int = 4000
    api_max_history_turns: int = 20
    api_max_top_k: int = 10
    drive_folder_id: str = ""
    drive_credentials_file: Path | None = None
    drive_ingestion_dir: Path = Path("data/drive")
    drive_max_file_bytes: int = 25 * 1024 * 1024

    def validate(self) -> "Settings":
        if self.chunk_size < 8:
            raise ValueError("CHUNK_SIZE must be at least 8 tokens")
        if self.chunk_overlap < 0 or self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be non-negative and smaller than CHUNK_SIZE")
        if not self.collection_name.strip():
            raise ValueError("QDRANT_COLLECTION must not be empty")
        if not self.llm_model.strip():
            raise ValueError("LLM_MODEL must not be empty")
        if self.llm_timeout <= 0:
            raise ValueError("LLM_TIMEOUT_SECONDS must be positive")
        if self.llm_max_output_tokens < 1:
            raise ValueError("LLM_MAX_OUTPUT_TOKENS must be positive")
        if self.api_port < 1 or self.api_port > 65535:
            raise ValueError("API_PORT must be between 1 and 65535")
        if self.api_max_question_chars < 1 or self.api_max_history_turns < 1 or self.api_max_top_k < 1:
            raise ValueError("API request limits must be positive")
        if self.drive_max_file_bytes < 1:
            raise ValueError("DRIVE_MAX_FILE_BYTES must be positive")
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
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        llm_timeout=float(os.getenv("LLM_TIMEOUT_SECONDS", "30")),
        llm_max_output_tokens=int(os.getenv("LLM_MAX_OUTPUT_TOKENS", "1200")),
        conversation_db_path=Path(os.getenv("CONVERSATION_DB_PATH", "data/conversations.sqlite3")).resolve(),
        api_bearer_token=os.getenv("API_BEARER_TOKEN", ""),
        api_host=os.getenv("API_HOST", "127.0.0.1"),
        api_port=int(os.getenv("API_PORT", "8000")),
        api_max_question_chars=int(os.getenv("API_MAX_QUESTION_CHARS", "4000")),
        api_max_history_turns=int(os.getenv("API_MAX_HISTORY_TURNS", "20")),
        api_max_top_k=int(os.getenv("API_MAX_TOP_K", "10")),
        drive_folder_id=os.getenv("GOOGLE_DRIVE_FOLDER_ID", ""),
        drive_credentials_file=(Path(os.environ["GOOGLE_SERVICE_ACCOUNT_FILE"]).resolve()
                                if os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE") else None),
        drive_ingestion_dir=Path(os.getenv("DRIVE_INGESTION_DIR", "data/drive")).resolve(),
        drive_max_file_bytes=int(os.getenv("DRIVE_MAX_FILE_BYTES", str(25 * 1024 * 1024))),
    ).validate()
