import json
import logging
import hashlib
from pathlib import Path
from typing import Any, Dict, List
from dataclasses import dataclass, field

from sentence_transformers import SentenceTransformer
from tqdm import tqdm

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

PARSED_DIR = Path("data/chunks")
EMBEDDING_MODEL_NAME = "BAAI/bge-base-en-v1.5" # we consider BAAI because policy documents are dense and it has a stronger recall for complex regulatory language

@dataclass
class PolicyChunk:
    chunk_id: str
    text: str
    metadata: dict = field(default_factory=dict)

def chunk_text(page_data: Dict[str, Any], chunk_size: int = 1000, overlap: int = 200) -> List[PolicyChunk]:
    """
    Splits page text into overlapping chunks to ensure semantic context isn't 
    lost across hard boundaries.
    """
    text = page_data["raw_text"]
    words = text.split()
    chunks = []
    
    # Convert token limits roughly to word limits (approx 1.3 tokens per word)
    word_chunk_size = int(chunk_size / 1.3)
    word_overlap = int(overlap / 1.3)
    
    for i in range(0, len(words), word_chunk_size - word_overlap):
        chunk_words = words[i: i + word_chunk_size]
        chunk_text = " ".join(chunk_words)
        
        # Create a deterministic ID based on the text content
        chunk_id = hashlib.md5(chunk_text.encode('utf-8')).hexdigest()
        
        # Inject the metadata into the payload so it travels with the vector
        metadata = {
            "source_file": page_data["source_file"],
            "title": page_data["title"],
            "issuing_body": page_data["issuing_body"],
            "page_number": page_data["page_number"]
        }
        
        # Prepend the title to the text to give the embedding model maximum context
        enriched_text = f"Document: {metadata['title']}\n{chunk_text}"
        
        chunks.append(PolicyChunk(chunk_id=chunk_id, text=enriched_text, metadata=metadata))
        
    return chunks

def main():
    input_file = PARSED_DIR / "parsed_pages.jsonl"
    if not input_file.exists():
        log.error(f"Input file {input_file} not found. Run ingest.py first.")
        return

    # 1. Load and chunk the parsed pages
    log.info("Loading parsed pages and generating overlapping chunks...")
    all_chunks: List[PolicyChunk] = []
    with open(input_file, "r", encoding="utf-8") as f:
        for line in f:
            page_data = json.loads(line)
            page_chunks = chunk_text(page_data)
            all_chunks.extend(page_chunks)
            
    log.info(f"Generated {len(all_chunks)} chunks.")

    # 2. Load the embedding model
    log.info(f"Loading embedding model: {EMBEDDING_MODEL_NAME}...")
    model = SentenceTransformer(EMBEDDING_MODEL_NAME)

    # 3. Embed the chunks
    log.info("Embedding chunks...")
    texts_to_embed = [c.text for c in all_chunks]
    
    # BGE models require a specific prompt for retrieval instructions
    prompt = "Represent this sentence for searching relevant passages: "
    texts_to_embed = [prompt + t for t in texts_to_embed]

    embeddings = model.encode(
        texts_to_embed, 
        batch_size=32, 
        show_progress_bar=True, 
        normalize_embeddings=True
    )

    # 4. Save the finalized records ready for Qdrant
    output_file = PARSED_DIR / "embedded_chunks.jsonl"
    with open(output_file, "w", encoding="utf-8") as f:
        for chunk, embedding in zip(all_chunks, embeddings):
            record = {
                "id": chunk.chunk_id,
                "vector": embedding.tolist(),
                "payload": {
                    "text": chunk.text,
                    **chunk.metadata
                }
            }
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            
    log.info(f"Saved embedded records to {output_file}. Ready for retrieval.")

if __name__ == "__main__":
    main()
