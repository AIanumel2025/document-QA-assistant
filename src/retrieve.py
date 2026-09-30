"""Retrieval of evidence candidates from the persistent index."""

from typing import Any

from qdrant_client.http import models

from .config import Settings
from .embed import EmbeddingModel
from .index import PersistentIndex


class PolicyRetriever:
    def __init__(self, settings: Settings, embedder: EmbeddingModel | None = None):
        self.index = PersistentIndex(settings, embedder=embedder)

    def close(self) -> None:
        self.index.close()

    def search(self, query: str, top_k: int = 5, filter_dict: dict[str, Any] | None = None) -> list[dict]:
        if not query.strip():
            raise ValueError("query must not be empty")
        if top_k < 1:
            raise ValueError("top_k must be positive")
        if self.index.point_count() == 0:
            raise RuntimeError("The persistent index is empty. Run the index command first.")
        query_filter = None
        if filter_dict:
            query_filter = models.Filter(must=[
                models.FieldCondition(key=key, match=models.MatchValue(value=value))
                for key, value in filter_dict.items()
            ])
        vector = self.index.embedder.encode_query(query).tolist()
        hits = self.index.client.search(
            collection_name=self.index.settings.collection_name,
            query_vector=vector,
            query_filter=query_filter,
            limit=top_k,
            with_payload=True,
        )
        return [{"id": str(hit.id), "score": hit.score, **dict(hit.payload or {})} for hit in hits]
