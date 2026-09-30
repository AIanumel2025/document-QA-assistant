"""Command-line entry point for indexing, retrieval, and grounded answers."""

import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path
import sys
import sqlite3

from .config import get_settings
from .index import PersistentIndex
from .retrieve import PolicyRetriever
from .generate import OpenAIModelAdapter
from .pipeline import AnswerPipeline
from .evaluate import evaluate_cases, load_cases
from .schemas import AnswerResult, ResultStatus
from .conversation import ConversationService, ConversationStore
from .resolve import OpenAIFollowUpResolver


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
    ask.add_argument("--conversation-id", help="persist and resolve follow-ups in this explicit scope")
    history = commands.add_parser("conversation-history", help="show ordered turns in one conversation")
    history.add_argument("conversation_id")
    history.add_argument("--json", action="store_true")
    unresolved = commands.add_parser("unresolved-list", help="list durable unresolved questions")
    unresolved.add_argument("--all", action="store_true", help="include resolved records")
    unresolved.add_argument("--json", action="store_true")
    retry = commands.add_parser("unresolved-retry", help="retry one unresolved question against the current index")
    retry.add_argument("unresolved_id", type=int)
    retry.add_argument("--json", action="store_true")
    retry.add_argument("--top-k", type=int, default=5)
    evaluate = commands.add_parser("evaluate", help="run labelled live acceptance cases")
    evaluate.add_argument("--cases", type=Path, default=Path("docs/evaluation-fixtures.json"))
    evaluate.add_argument("--top-k", type=int, default=5)
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    resource = None
    store = None
    try:
        settings = get_settings()
        if args.command == "index":
            if args.source_dir:
                settings = replace(settings, source_dir=args.source_dir.resolve())
            resource = PersistentIndex(settings)
            report = resource.index_directory()
            print(json.dumps({**asdict(report), "partial": report.partial}, indent=2, default=str))
            return 1 if report.failures else 0
        if args.command in {"conversation-history", "unresolved-list"}:
            store = ConversationStore(settings.conversation_db_path)
            if args.command == "conversation-history":
                rows = [vars(turn) for turn in store.history(args.conversation_id)]
            else:
                rows = store.list_unresolved(args.all)
            if args.json:
                print(json.dumps(rows, indent=2))
            elif rows:
                for row in rows:
                    print(f"{row.get('id')}\t{row.get('status')}\t{row.get('original_question')}")
            else:
                print("No records.")
            return 0
        if args.command != "search":
            model = OpenAIModelAdapter(settings.openai_api_key, settings.llm_model,
                                       settings.llm_timeout, settings.llm_max_output_tokens)
        resource = PolicyRetriever(settings)
        if args.command == "search":
            print(json.dumps(resource.search(args.query, top_k=args.top_k), indent=2))
            return 0
        pipeline = AnswerPipeline(resource, model, args.top_k)
        if args.command == "ask":
            if args.conversation_id:
                store = ConversationStore(settings.conversation_db_path)
                service = ConversationService(store, OpenAIFollowUpResolver(model), pipeline.ask)
                result = service.ask(args.conversation_id, args.question)
            else:
                result = pipeline.ask(args.question)
            print(json.dumps(result.to_dict(), indent=2) if args.json else
                  (result.answer if result.status not in {ResultStatus.ERROR, ResultStatus.CLARIFICATION_REQUIRED}
                   else (f"error: {result.error}" if result.status is ResultStatus.ERROR
                         else "clarification required: ambiguous reference")))
            return {"answered": 0, "abstained": 1, "error": 2, "clarification_required": 3}[result.status.value]
        if args.command == "unresolved-retry":
            store = ConversationStore(settings.conversation_db_path)
            service = ConversationService(store, OpenAIFollowUpResolver(model), pipeline.ask)
            result = service.retry(args.unresolved_id)
            print(json.dumps(result.to_dict(), indent=2) if args.json else
                  (result.answer if result.status is not ResultStatus.ERROR else f"error: {result.error}"))
            return {"answered": 0, "abstained": 1, "error": 2, "clarification_required": 3}[result.status.value]
        report = evaluate_cases(load_cases(args.cases), pipeline.ask)
        print(json.dumps(report, indent=2))
        return 0 if report["all_passed"] else 1
    except (RuntimeError, ValueError, OSError, sqlite3.Error) as exc:
        error = (f"conversation storage failed: {type(exc).__name__}"
                 if isinstance(exc, sqlite3.Error) else str(exc))
        if getattr(args, "json", False):
            result = AnswerResult(ResultStatus.ERROR, error=error)
            print(json.dumps(result.to_dict(), indent=2))
        else:
            print(f"error: {error}", file=sys.stderr)
        return 2
    finally:
        try:
            if resource is not None:
                resource.close()
        finally:
            if store is not None:
                store.close()


if __name__ == "__main__":
    raise SystemExit(main())

