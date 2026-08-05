from __future__ import annotations

import json
from pathlib import Path
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from groot.query_api import build_query_server
from groot.query_service import GovernedQueryService


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class QueryApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = build_query_server(
            GovernedQueryService(PROJECT_ROOT), "127.0.0.1", 0
        )
        cls.port = cls.server.server_address[1]
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def _get(self, path: str) -> tuple[int, dict]:
        with urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5) as response:
            return response.status, json.loads(response.read())

    def _post(self, payload: dict) -> tuple[int, dict]:
        request = Request(
            f"http://127.0.0.1:{self.port}/v1/query",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            return error.code, json.loads(error.read())

    def test_health_and_catalog_are_available(self) -> None:
        status, health = self._get("/health")
        self.assertEqual(status, 200)
        self.assertEqual(health["status"], "UP")
        status, catalog = self._get("/v1/catalog")
        self.assertEqual(status, 200)
        self.assertEqual(len(catalog["entries"]), 12)

    def test_cq_and_natural_language_requests_return_governed_answers(self) -> None:
        status, direct = self._post({"cqId": "CQ-07"})
        self.assertEqual(status, 200)
        self.assertEqual(direct["causalStatus"], "dependency-only")
        status, routed = self._post(
            {"question": "R&D 소재 변경이 과거 실패 조건을 다시 도입합니까?"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(routed["request"]["cqId"], "CQ-11")

    def test_raw_query_fields_and_unallowlisted_scope_are_rejected(self) -> None:
        status, error = self._post(
            {"cqId": "CQ-05", "rawTypeQL": "delete $x;"}
        )
        self.assertEqual(status, 400)
        self.assertEqual(error["error"], "invalid-query")
        status, error = self._post(
            {"cqId": "CQ-05", "parameters": {"planId": "PLAN-INJECTED"}}
        )
        self.assertEqual(status, 400)
        self.assertIn("outside the allowed scope", error["detail"])


if __name__ == "__main__":
    unittest.main()
