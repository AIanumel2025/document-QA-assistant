"""Command-line entry point for indexing and evidence retrieval."""

import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path
import sys

from .config import get_settings
from .index import PersistentIndex
from .retrieve import PolicyRetriever


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Persistent document retrieval")
    commands = root.add_subparsers(dest="command", required=True)
    index = commands.add_parser("index", help="index PDFs under the approved source directory")
    index.add_argument("--source-dir", type=Path, help="override APPROVED_SOURCE_DIR")
    search = commands.add_parser("search", help="retrieve evidence candidates")
    search.add_argument("query")
    search.add_argument("--top-k", type=int, default=5)
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    settings = get_settings()
    if args.command == "index":
        if args.source_dir:
            settings = replace(settings, source_dir=args.source_dir.resolve())
        index = PersistentIndex(settings)
        try:
            report = index.index_directory()
            print(json.dumps({**asdict(report), "partial": report.partial}, indent=2, default=str))
            return 1 if report.failures else 0
        finally:
            index.close()
    retriever = PolicyRetriever(settings)
    try:
        print(json.dumps(retriever.search(args.query, top_k=args.top_k), indent=2))
        return 0
    except (RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    finally:
        retriever.close()


if __name__ == "__main__":
    raise SystemExit(main())
