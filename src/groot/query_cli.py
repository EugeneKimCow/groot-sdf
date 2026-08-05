"""Command-line interface for the governed query catalog."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from groot.query_runtime import LiveQueryRuntime
from groot.query_service import GovernedQueryService
from groot.query_intent import build_local_llm_intent_resolver


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def parse_parameters(values: Sequence[str]) -> dict[str, str]:
    parameters: dict[str, str] = {}
    for value in values:
        if "=" not in value:
            raise ValueError("query parameters must use NAME=VALUE")
        name, bound = value.split("=", 1)
        if not name or not bound or name in parameters:
            raise ValueError("query parameters must be unique non-empty NAME=VALUE pairs")
        parameters[name] = bound
    return parameters


def _run(service: GovernedQueryService, args: argparse.Namespace) -> dict | list:
    if args.list:
        return service.list_catalog()
    parameters = parse_parameters(args.param)
    if args.cq:
        return service.execute(args.cq, parameters)
    if args.question:
        return service.query_text(args.question, parameters)
    raise ValueError("provide --cq, --question, or --list")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="groot-query")
    selector = parser.add_mutually_exclusive_group()
    selector.add_argument("--cq", help="execute a locked CQ ID such as CQ-11")
    selector.add_argument("--question", help="route a natural-language question")
    parser.add_argument("--list", action="store_true", help="list the CQ catalog")
    parser.add_argument(
        "--param", action="append", default=[], metavar="NAME=VALUE"
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="verify the answer against live PostgreSQL, TypeDB, Neo4j, and pgvector",
    )
    parser.add_argument(
        "--llm-route",
        action="store_true",
        help="use the local model only to select a bounded CQ ID",
    )
    parser.add_argument("--compact", action="store_true")
    args = parser.parse_args(argv)
    if args.list and (args.cq or args.question or args.param):
        parser.error("--list cannot be combined with a query or parameters")
    if args.llm_route and not args.question:
        parser.error("--llm-route requires --question")
    try:
        if args.live:
            with LiveQueryRuntime(PROJECT_ROOT) as service:
                if args.llm_route:
                    service.intent_resolver = build_local_llm_intent_resolver(
                        service.catalog
                    )
                result = _run(service, args)
        else:
            service = GovernedQueryService(PROJECT_ROOT)
            if args.llm_route:
                service.intent_resolver = build_local_llm_intent_resolver(
                    service.catalog
                )
            result = _run(service, args)
    except (KeyError, ValueError, RuntimeError) as error:
        parser.error(str(error))
    print(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=None if args.compact else 2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
