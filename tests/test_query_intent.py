from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping
import unittest

from groot.llm import LLMSettings, OpenAICompatibleLLMClient
from groot.query_catalog import load_query_catalog
from groot.query_intent import LLMQueryIntentResolver
from groot.query_service import GovernedQueryService


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class IntentTransport:
    def post_json(
        self,
        url: str,
        headers: Mapping[str, str],
        payload: Mapping[str, Any],
        timeout_seconds: float,
    ) -> Mapping[str, Any]:
        content = json.dumps(
            {
                "cq_id": "CQ-11",
                "rationale_ko": "소재 변경과 과거 실패 조건을 묻는 질문입니다.",
            },
            ensure_ascii=False,
        )
        return {
            "model": "model.gguf",
            "choices": [
                {
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                }
            ],
        }


class LLMQueryIntentTests(unittest.TestCase):
    def test_untrusted_intent_can_select_only_a_governed_handler(self) -> None:
        catalog = load_query_catalog(PROJECT_ROOT)
        resolver = LLMQueryIntentResolver(
            OpenAICompatibleLLMClient(LLMSettings(), IntentTransport()), catalog
        )
        service = GovernedQueryService(
            PROJECT_ROOT, catalog=catalog, intent_resolver=resolver
        )
        response = service.query_text(
            "R&D 소재 변경이 과거 실패 조건을 다시 도입합니까?"
        )
        routing = response["request"]["routing"]
        self.assertEqual(response["request"]["cqId"], "CQ-11")
        self.assertEqual(routing["mode"], "llm-bounded-intent")
        self.assertEqual(routing["trustStatus"], "untrusted-intent-proposal")
        self.assertFalse(response["authority"]["autonomousExecutionAllowed"])

    def test_committed_live_intent_evaluation_passes_every_gate(self) -> None:
        evaluation = json.loads(
            (
                PROJECT_ROOT
                / "llm/evaluations/2026-08-05-v0.5.0-query-intent.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(evaluation["summary"]["gateStatus"], "passed")
        self.assertEqual(evaluation["summary"]["passedCases"], 4)
        for case in evaluation["cases"]:
            self.assertTrue(case["passed"])
            self.assertTrue(case["gates"]["noRawQuery"])
            self.assertTrue(case["gates"]["noParameters"])
            self.assertTrue(case["gates"]["liveVerification"])


if __name__ == "__main__":
    unittest.main()
