from __future__ import annotations

import os
import unittest

from groot.llm import LLMSettings, OpenAICompatibleLLMClient


@unittest.skipUnless(
    os.getenv("GROOT_RUN_LLM_INTEGRATION") == "1",
    "set GROOT_RUN_LLM_INTEGRATION=1 to test the local model server",
)
class LocalLLMIntegrationTests(unittest.TestCase):
    def test_model_returns_a_bounded_structured_proposal(self) -> None:
        client = OpenAICompatibleLLMClient(LLMSettings.from_env())

        proposal = client.propose_typeql(
            objective="Return a read-only query for material MAT-001.",
            scope_id="material:MAT-001",
            available_evidence=("fixture:typedb/v0_1_valid",),
        )

        self.assertEqual(proposal.scope_id, "material:MAT-001")
        self.assertEqual(proposal.model, LLMSettings.from_env().model)
        self.assertTrue(proposal.served_model.strip())
        self.assertTrue(proposal.query.strip())
        self.assertIsNotNone(proposal.usage)
        self.assertGreater(proposal.usage.total_tokens, 0)
        self.assertIsNotNone(proposal.timings)
        self.assertGreater(proposal.timings.completion_tokens_per_second, 0)
        self.assertIn(
            proposal.causal_claim,
            {"none", "hypothesis"},
        )
        self.assertEqual(len(proposal.response_sha256), 64)


if __name__ == "__main__":
    unittest.main()
