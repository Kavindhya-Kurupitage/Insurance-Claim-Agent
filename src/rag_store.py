import hashlib
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction
from openai import OpenAI

import config


class RAGStore:
    """Vector store for insurance policy documents."""

    COLLECTION_NAME = "insurance_policies"

    def __init__(self) -> None:
        if not config.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is required for RAG embeddings.")

        config.CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        self._client = OpenAI(api_key=config.OPENAI_API_KEY)
        self._embedding_fn = OpenAIEmbeddingFunction(
            api_key=config.OPENAI_API_KEY,
            model_name=config.OPENAI_EMBEDDING_MODEL,
        )
        self._chroma = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
        self._collection = self._chroma.get_or_create_collection(
            name=self.COLLECTION_NAME,
            embedding_function=self._embedding_fn,
            metadata={"hnsw:space": "cosine"},
        )

    @staticmethod
    def _chunk_text(text: str, chunk_size: int = 800, overlap: int = 100) -> list[str]:
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        chunks: list[str] = []
        current = ""

        for para in paragraphs:
            if len(current) + len(para) + 2 <= chunk_size:
                current = f"{current}\n\n{para}".strip() if current else para
            else:
                if current:
                    chunks.append(current)
                if len(para) <= chunk_size:
                    current = para
                else:
                    words = para.split()
                    current = ""
                    for word in words:
                        if len(current) + len(word) + 1 <= chunk_size:
                            current = f"{current} {word}".strip()
                        else:
                            if current:
                                chunks.append(current)
                            current = word

        if current:
            chunks.append(current)

        if overlap > 0 and len(chunks) > 1:
            overlapped = [chunks[0]]
            for i in range(1, len(chunks)):
                prev_tail = chunks[i - 1][-overlap:]
                overlapped.append(f"{prev_tail}\n{chunks[i]}")
            return overlapped

        return chunks

    @staticmethod
    def _doc_id(source: str, chunk_index: int, content: str) -> str:
        digest = hashlib.md5(f"{source}:{chunk_index}:{content[:200]}".encode()).hexdigest()
        return digest

    def ingest_directory(self, policies_dir: Path | None = None) -> int:
        """Load all .txt policy files into the vector store. Returns chunk count."""
        policies_dir = policies_dir or config.POLICIES_DIR
        if not policies_dir.exists():
            raise FileNotFoundError(f"Policies directory not found: {policies_dir}")

        total_chunks = 0
        for path in sorted(policies_dir.glob("*.txt")):
            text = path.read_text(encoding="utf-8")
            chunks = self._chunk_text(text)
            ids = [self._doc_id(path.name, i, c) for i, c in enumerate(chunks)]
            metadatas = [{"source": path.name, "chunk_index": i} for i in range(len(chunks))]

            self._collection.upsert(
                ids=ids,
                documents=chunks,
                metadatas=metadatas,
            )
            total_chunks += len(chunks)

        return total_chunks

    def retrieve(self, query: str, top_k: int = 5) -> list[dict]:
        """Return relevant policy chunks for a claim query."""
        if self._collection.count() == 0:
            raise RuntimeError(
                "RAG database is empty. Run: python scripts/ingest_policies.py"
            )

        results = self._collection.query(
            query_texts=[query],
            n_results=min(top_k, self._collection.count()),
        )

        documents = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        return [
            {
                "content": doc,
                "source": meta.get("source", "unknown"),
                "score": 1 - dist if dist is not None else None,
            }
            for doc, meta, dist in zip(documents, metadatas, distances)
        ]

    def format_context(self, chunks: list[dict]) -> str:
        if not chunks:
            return "No relevant policy documents found."
        parts = []
        for i, chunk in enumerate(chunks, 1):
            parts.append(f"[Source: {chunk['source']}]\n{chunk['content']}")
        return "\n\n---\n\n".join(parts)

    @property
    def document_count(self) -> int:
        return self._collection.count()
