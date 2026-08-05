"""Entrypoint for the local governed-query HTTP API."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from groot.query_api import build_query_server
from groot.query_runtime import LiveQueryRuntime
from groot.query_service import GovernedQueryService
from groot.query_intent import build_local_llm_intent_resolver


PROJECT_ROOT = Path(__file__).resolve().parents[2]
_LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


def main() -> int:
    parser = argparse.ArgumentParser(prog="groot-query-api")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--llm-route", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    allow_remote = os.environ.get("GROOT_QUERY_ALLOW_REMOTE", "0").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    if args.host not in _LOCAL_HOSTS and not allow_remote:
        parser.error("non-loopback binding requires GROOT_QUERY_ALLOW_REMOTE=1")

    runtime = LiveQueryRuntime(PROJECT_ROOT) if args.live else None
    service = (
        runtime.__enter__() if runtime is not None else GovernedQueryService(PROJECT_ROOT)
    )
    if args.llm_route:
        service.intent_resolver = build_local_llm_intent_resolver(service.catalog)
    server = build_query_server(service, args.host, args.port)
    try:
        print(f"GROOT query API listening on http://{args.host}:{args.port}")
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if runtime is not None:
            runtime.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
