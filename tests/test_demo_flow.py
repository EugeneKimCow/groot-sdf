from __future__ import annotations

import json
from pathlib import Path
import unittest

from groot.demo_flow import DemoFlowRunner, canonical_demo_result
from groot.query_service import GovernedQueryService


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class DemoFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.runner = DemoFlowRunner(
            PROJECT_ROOT, GovernedQueryService(PROJECT_ROOT)
        )

    def test_sop_and_rd_flows_pass_their_authority_boundaries(self) -> None:
        result = self.runner.run()
        self.assertEqual(len(result["flows"]), 2)
        self.assertTrue(all(flow["status"] == "passed" for flow in result["flows"]))
        rd = next(
            flow
            for flow in result["flows"]
            if flow["flowId"] == "RD-CHANGE-RISK-END-TO-END"
        )
        cq11 = next(step for step in rd["steps"] if step["cqId"] == "CQ-11")
        self.assertEqual(cq11["causalStatus"], "non-causal-condition-match")
        self.assertEqual(cq11["authority"]["status"], "approval-required")

    def test_every_demo_step_contains_time_and_content_addressed_evidence(self) -> None:
        result = self.runner.run()
        for flow in result["flows"]:
            for step in flow["steps"]:
                self.assertTrue(step["logicalAsOf"])
                self.assertTrue(step["evidence"])
                self.assertTrue(all(len(item["sha256"]) == 64 for item in step["evidence"]))

    def test_committed_expected_result_matches_offline_replay(self) -> None:
        expected_path = PROJECT_ROOT / "demo/v0.5.0/expected-results.json"
        expected = json.loads(expected_path.read_text(encoding="utf-8"))
        actual = self.runner.run()
        self.assertEqual(actual, expected)
        self.assertEqual(canonical_demo_result(actual), expected_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
