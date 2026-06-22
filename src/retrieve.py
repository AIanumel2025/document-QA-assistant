import logging
from typing import List, Dict, Any, Optional
from qdrant_client import QdrantClient
from qdrant_client.http import models
from sentence_transformers import SentenceTransformer

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

# Constants (Match these to your embed.py)
COLLECTION_NAME = "policy_docs"
EMBEDDING_MODEL_NAME = "BAAI/bge-base-en-v1.5"

class PolicyRetriever:
    def __init__(self, location=":memory:"):
        self.client = QdrantClient(location=location)
        self.model = SentenceTransformer(EMBEDDING_MODEL_NAME)
        self._ensure_collection()

    def _ensure_collection(self):
        if not self.client.collection_exists(COLLECTION_NAME):
            self.client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=models.VectorParams(size=768, distance=models.Distance.COSINE),
            )
            # Create payload index for faster filtering on metadata
            self.client.create_payload_index(
                collection_name=COLLECTION_NAME,
                field_name="issuing_body",
                field_schema=models.PayloadSchemaType.KEYWORD
            )

    def search(self, query: str, filter_dict: Optional[Dict[str, Any]] = None, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Embeds the query and performs a filtered vector search in Qdrant.
        """
        prompt = "Represent this sentence for searching relevant passages: "
        query_embedding = self.model.encode(prompt + query).tolist()

        # Build Qdrant filters if provided
        query_filter = None
        if filter_dict:
            must_clauses = [
                models.FieldCondition(key=k, match=models.MatchValue(value=v))
                for k, v in filter_dict.items()
            ]
            query_filter = models.Filter(must=must_clauses)

        results = self.client.search(
            collection_name=COLLECTION_NAME,
            query_vector=query_embedding,
            query_filter=query_filter,
            limit=top_k,
            with_payload=True
        )

        return [{"text": r.payload["text"], "metadata": {k:v for k,v in r.payload.items() if k != "text"}} for r in results]
