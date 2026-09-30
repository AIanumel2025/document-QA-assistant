"""Command-line entry point for indexing, retrieval, and grounded answers."""

import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path
import sys

from .config import get_settings
from .index import PersistentIndex
from .retrieve import PolicyRetriever
from .generate import OpenAIModelAdapter
from .pipeline import AnswerPipeline
from .evaluate import evaluate_cases, load_cases


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Persistent document retrieval")
    commands = root.add_subparsers(dest="command", required=True)
    index = commands.add_parser("index", help="index PDFs under the approved source directory")
    index.add_argument("--source-dir", type=Path, help="override APPROVED_SOURCE_DIR")
    search = commands.add_parser("search", help="retrieve evidence candidates")
    search.add_argument("query")
    search.add_argument("--top-k", type=int, default=5)
    ask = commands.add_parser("ask", help="answer from retrieved approved evidence")
    ask.add_argument("question")
    ask.add_argument("--top-k", type=int, default=5)
    ask.add_argument("--json", action="store_true", help="emit the machine-readable result")
    evaluate = commands.add_parser("evaluate", help="run labelled live acceptance cases")
    evaluate.add_argument("--cases", type=Path, default=Path("docs/evaluation-fixtures.json"))
    evaluate.add_argument("--top-k", type=int, default=5)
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
        if args.command == "search":
            print(json.dumps(retriever.search(args.query, top_k=args.top_k), indent=2))
            return 0
        model = OpenAIModelAdapter(settings.openai_api_key, settings.llm_model,
                                   settings.llm_timeout, settings.llm_max_output_tokens)
        pipeline = AnswerPipeline(retriever, model, args.top_k)
        if args.command == "ask":
            result = pipeline.ask(args.question)
            print(json.dumps(result.to_dict(), indent=2) if args.json else
                  (result.answer if result.status.value != "error" else f"error: {result.error}"))
            return {"answered": 0, "abstained": 1, "error": 2}[result.status.value]
        report = evaluate_cases(load_cases(args.cases), pipeline.ask)
        print(json.dumps(report, indent=2))
        return 0 if report["all_passed"] else 1
    except (RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    finally:
        retriever.close()


if __name__ == "__main__":
    raise SystemExit(main())
