"""Load policy documents into the ChromaDB vector store."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from src.rag_store import RAGStore


def main() -> None:
    print(f"Loading policies from: {config.POLICIES_DIR}")
    rag = RAGStore()
    count = rag.ingest_directory()
    print(f"Done — {count} chunks indexed in {config.CHROMA_DIR}")


if __name__ == "__main__":
    main()
