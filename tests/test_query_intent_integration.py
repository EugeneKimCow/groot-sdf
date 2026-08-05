from __future__ import annotations

import os
from pathlib import Path
import unittest

from groot.llm import LLMSettings, OpenAICompatibleLLMClient
from groot.query_catalog import load_query_catalog
from groot.query_intent import LLMQueryIntentResolver
from groot.query_service import GovernedQueryService


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUN_INTEGRATION = os.environ.get("GROOT_RUN_LLM_INTEGRATION") == "1"


@unittest.skipUnless(
    RUN_INTEGRATION,
    "set GROOT_RUN_LLM_INTEGRATION=1 to test LLM query intent routing",
)
class LLMQueryIntentIntegrationTests(unittest.TestCase):
    def test_local_model_selects_cq_11_without_generating_a_query(self) -> None:
        catalog = load_query_catalog(PROJECT_ROOT)
        resolver = LLMQueryIntentResolver(
            OpenAICompatibleLLMClient(LLMSettings.from_env()), catalog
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
        self.assertNotIn("query", routing)
        self.assertNotIn("parameters", routing)


if __name__ == "__main__":
    unittest.main()
