"""Entry point for the Insurance Claim Agent."""

import argparse
import logging
import sys
from pathlib import Path

# Allow running as `python main.py` from project root
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config


def setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def cmd_ingest(_: argparse.Namespace) -> None:
    from src.rag_store import RAGStore

    rag = RAGStore()
    count = rag.ingest_directory()
    print(f"Ingested {count} policy chunks into RAG database ({config.CHROMA_DIR})")


def cmd_run(args: argparse.Namespace) -> None:
    from src.agent import InsuranceClaimAgent

    agent = InsuranceClaimAgent()
    if args.once:
        count = agent.run_once()
        print(f"Processed {count} claim email(s).")
    else:
        agent.run_forever()


def cmd_test_rag(args: argparse.Namespace) -> None:
    from src.rag_store import RAGStore

    rag = RAGStore()
    chunks = rag.retrieve(args.query, top_k=3)
    print(rag.format_context(chunks))


def main() -> None:
    parser = argparse.ArgumentParser(description="Insurance Claim Agent")
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)

    ingest_p = sub.add_parser("ingest", help="Load policy docs into RAG database")
    ingest_p.set_defaults(func=cmd_ingest)

    run_p = sub.add_parser("run", help="Start the claim processing agent")
    run_p.add_argument("--once", action="store_true", help="Process inbox once and exit")
    run_p.set_defaults(func=cmd_run)

    test_p = sub.add_parser("test-rag", help="Test RAG retrieval with a query")
    test_p.add_argument("query", help="Search query")
    test_p.set_defaults(func=cmd_test_rag)

    args = parser.parse_args()
    setup_logging(args.verbose)
    args.func(args)


if __name__ == "__main__":
    main()
