"""Tokenizer-aware chunking and BGE embeddings."""

from dataclasses import dataclass
import uuid

from sentence_transformers import SentenceTransformer

from .ingest import PageRecord

QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "
POINT_NAMESPACE = uuid.UUID("cf790765-ccdb-48d6-b817-58d5dbcedd09")


@dataclass
class DocumentChunk:
    point_id: str
    text: str
    embedding_input: str
    payload: dict


class EmbeddingModel:
    """One reusable SentenceTransformer and its actual tokenizer."""

    def __init__(self, model_name: str):
        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        self.tokenizer = self.model.tokenizer

    @property
    def dimension(self) -> int:
        return self.model.get_sentence_embedding_dimension()

    def encode_documents(self, texts: list[str]):
        return self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False)

    def encode_query(self, query: str):
        return self.model.encode(QUERY_INSTRUCTION + query, normalize_embeddings=True, show_progress_bar=False)


def make_point_id(page: PageRecord, chunk_position: int) -> str:
    key = f"{page.source_identity}\0{page.document_version}\0{page.page_number}\0{chunk_position}"
    return str(uuid.uuid5(POINT_NAMESPACE, key))


def chunk_page(page: PageRecord, tokenizer, chunk_size: int, overlap: int) -> list[DocumentChunk]:
    if chunk_size < 8 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("chunk_size must be >= 8 and overlap must be in [0, chunk_size)")
    model_limit = getattr(tokenizer, "model_max_length", chunk_size)
    if isinstance(model_limit, int) and model_limit < 1_000_000 and chunk_size > model_limit:
        raise ValueError(f"chunk_size {chunk_size} exceeds tokenizer limit {model_limit}")

    prefix = f"Document: {page.title}\n"
    prefix_ids = tokenizer.encode(prefix, add_special_tokens=False)
    special_count = tokenizer.num_special_tokens_to_add(pair=False)
    body_budget = chunk_size - len(prefix_ids) - special_count
    if body_budget <= overlap:
        raise ValueError("title metadata leaves no usable token budget after overlap")
    body_ids = tokenizer.encode(page.raw_text, add_special_tokens=False)
    chunks: list[DocumentChunk] = []
    start = 0
    position = 0
    while start < len(body_ids):
        end = min(start + body_budget, len(body_ids))
        # Decoding a token slice need not round-trip to the same token count.
        # Validate the complete input and shrink without truncating evidence.
        while True:
            body = tokenizer.decode(body_ids[start:end], skip_special_tokens=True).strip()
            embedding_input = prefix + body
            actual = tokenizer.encode(embedding_input, add_special_tokens=True, truncation=False)
            if len(actual) <= chunk_size:
                break
            if end - start == 1:
                raise ValueError("a single decoded body token exceeds the embedding budget")
            end -= min(end - start - 1, max(1, len(actual) - chunk_size))
        if not body:
            start = end
            continue
        payload = {
            "text": body,
            "source_file": page.source_file,
            "source_identity": page.source_identity,
            "document_version": page.document_version,
            "title": page.title,
            "page_number": page.page_number,
            "chunk_position": position,
        }
        chunks.append(DocumentChunk(make_point_id(page, position), body, embedding_input, payload))
        if end >= len(body_ids):
            break
        # A shrunken window may be smaller than overlap: always move forward.
        start += max(1, end - start - overlap)
        position += 1
    return chunks
