"""Manual subject-scoped RAG CLI.

Commands are explicit and never run on application startup:
    python -m app.rag.cli crawl --url https://example.com/page
    python -m app.rag.cli inventory
    python -m app.rag.cli index
    python -m app.rag.cli retrieve "What is backpropagation?"
"""
from __future__ import annotations

import argparse
import json

from app.rag.config import (
    DEFAULT_DEGREE,
    DEFAULT_DEPARTMENT,
    DEFAULT_SEMESTER,
    DEFAULT_SUBJECT,
    TOP_K_DEFAULT,
    SubjectScope,
)
from app.rag.crawler import crawl_urls
from app.rag.service import build_sources_inventory, build_subject_index, retrieve


def add_scope_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--department", default=DEFAULT_DEPARTMENT)
    parser.add_argument("--degree", default=DEFAULT_DEGREE)
    parser.add_argument("--semester", default=DEFAULT_SEMESTER)
    parser.add_argument("--subject", default=DEFAULT_SUBJECT)


def scope_from_args(args: argparse.Namespace) -> SubjectScope:
    return SubjectScope(args.department, args.degree, args.semester, args.subject)


def crawl_command(args: argparse.Namespace) -> int:
    result = crawl_urls(
        urls=args.url,
        scope=scope_from_args(args),
        max_pages=args.max_pages,
        max_depth=args.max_depth,
        delay_seconds=args.delay_seconds,
        timeout_seconds=args.timeout_seconds,
        overwrite=args.overwrite,
        path_prefixes=args.path_prefix or None,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("error_count", 0) == 0 else 1


def inventory_command(args: argparse.Namespace) -> int:
    result = build_sources_inventory(scope_from_args(args), ocr_mode=args.ocr)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("status") == "completed" else 1


def index_command(args: argparse.Namespace) -> int:
    result = build_subject_index(
        scope_from_args(args),
        overwrite=args.overwrite,
        ocr_mode=args.ocr,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("status") in ("completed", "skipped", "empty") else 1


def retrieve_command(args: argparse.Namespace) -> int:
    result = retrieve(scope_from_args(args), args.query, top_k=args.top_k)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("status") in ("ok", "no_results", "index_missing", "empty_query") else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manual subject-scoped RAG tools.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    crawl = subparsers.add_parser("crawl", help="Crawl explicit website URLs into Website/*.md.")
    crawl.add_argument("--url", action="append", required=True, help="Seed URL. Repeat for multiple URLs.")
    crawl.add_argument("--max-pages", type=int, default=20)
    crawl.add_argument("--max-depth", type=int, default=1)
    crawl.add_argument("--delay-seconds", type=float, default=1.0)
    crawl.add_argument("--timeout-seconds", type=int, default=20)
    crawl.add_argument("--path-prefix", action="append", help="Only crawl URLs under this path prefix. Repeat for multiple prefixes.")
    crawl.add_argument("--overwrite", action="store_true")
    add_scope_args(crawl)
    crawl.set_defaults(handler=crawl_command)

    inventory = subparsers.add_parser("inventory", help="Build sources.json and extract image assets without embeddings.")
    inventory.add_argument("--ocr", choices=("auto", "never", "always"), default="auto")
    add_scope_args(inventory)
    inventory.set_defaults(handler=inventory_command)

    index = subparsers.add_parser("index", help="Index Website/Web_Resources Markdown and Books PDFs.")
    index.add_argument("--overwrite", action="store_true", help="Replace an existing index after backing it up.")
    index.add_argument("--ocr", choices=("auto", "never", "always"), default="auto")
    add_scope_args(index)
    index.set_defaults(handler=index_command)

    retrieve_cmd = subparsers.add_parser("retrieve", help="Retrieve chunks from the subject index.")
    retrieve_cmd.add_argument("query")
    retrieve_cmd.add_argument("--top-k", type=int, default=TOP_K_DEFAULT)
    add_scope_args(retrieve_cmd)
    retrieve_cmd.set_defaults(handler=retrieve_command)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
