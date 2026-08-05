"""Small local-only JSON API for the governed query service."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from typing import Any
from urllib.parse import urlsplit

from groot.query_service import GovernedQueryService


MAX_REQUEST_BYTES = 65_536


def build_query_server(
    service: GovernedQueryService,
    host: str = "127.0.0.1",
    port: int = 8787,
) -> ThreadingHTTPServer:
    class QueryHandler(BaseHTTPRequestHandler):
        server_version = "GROOTQuery/0.5"

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _json(self, status: int, payload: Any) -> None:
            body = json.dumps(
                payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _path(self) -> str:
            return urlsplit(self.path).path

        def do_GET(self) -> None:  # noqa: N802
            path = self._path()
            if path == "/health":
                self._json(200, {"status": "UP", "service": "groot-query"})
                return
            if path == "/v1/catalog":
                self._json(200, {"entries": service.list_catalog()})
                return
            self._json(404, {"error": "not-found"})

        def do_POST(self) -> None:  # noqa: N802
            if self._path() != "/v1/query":
                self._json(404, {"error": "not-found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._json(400, {"error": "invalid-content-length"})
                return
            if length <= 0 or length > MAX_REQUEST_BYTES:
                self._json(413, {"error": "invalid-request-size"})
                return
            try:
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise ValueError("request body must be a JSON object")
                allowed = {"cqId", "question", "parameters"}
                if set(payload).difference(allowed):
                    raise ValueError("request contains unknown fields")
                cq_id = payload.get("cqId")
                question = payload.get("question")
                if (cq_id is None) == (question is None):
                    raise ValueError("provide exactly one of cqId or question")
                parameters = payload.get("parameters", {})
                if not isinstance(parameters, dict):
                    raise ValueError("parameters must be a JSON object")
                if cq_id is not None:
                    if not isinstance(cq_id, str):
                        raise ValueError("cqId must be a string")
                    answer = service.execute(cq_id, parameters)
                else:
                    if not isinstance(question, str):
                        raise ValueError("question must be a string")
                    answer = service.query_text(question, parameters)
            except (UnicodeDecodeError, json.JSONDecodeError, KeyError, ValueError) as error:
                self._json(400, {"error": "invalid-query", "detail": str(error)})
                return
            except RuntimeError as error:
                self._json(503, {"error": "verification-failed", "detail": str(error)})
                return
            self._json(200, answer)

    return ThreadingHTTPServer((host, port), QueryHandler)
