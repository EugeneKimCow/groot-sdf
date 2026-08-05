from __future__ import annotations

from pathlib import Path
import re
import unittest

from groot.query_service import GovernedQueryService


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SHA256 = re.compile(r"^[0-9a-f]{64}$")


class GovernedQueryServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.service = GovernedQueryService(PROJECT_ROOT)

    def test_every_cq_returns_evidence_time_causality_and_authority(self) -> None:
        for number in range(1, 13):
            response = self.service.execute(f"CQ-{number:02d}")
            self.assertRegex(response["fingerprint"], SHA256)
            self.assertTrue(response["logicalAsOf"])
            self.assertTrue(response["causalStatus"])
            self.assertFalse(response["authority"]["autonomousExecutionAllowed"])
            self.assertTrue(response["evidence"])
            self.assertTrue(
                all(SHA256.fullmatch(item["sha256"]) for item in response["evidence"])
            )

    def test_scope_counterfactual_and_unresolved_answers_match_locked_evidence(self) -> None:
        scope = self.service.execute("CQ-02")
        self.assertEqual(scope["answer"]["products"], ["FG-PCV-N78-12S"])
        self.assertEqual(scope["causalStatus"], "scope-only")

        counterfactual = self.service.execute("CQ-08")
        self.assertTrue(counterfactual["answer"]["deviationEliminated"])
        self.assertEqual(counterfactual["answer"]["counterfactualGapQuantity"], 0)

        unresolved = self.service.execute("CQ-12")
        self.assertTrue(unresolved["answer"]["requiresHumanReview"])
        self.assertEqual(unresolved["authority"]["status"], "human-review-required")

    def test_dependency_and_rd_answers_preserve_causal_boundaries(self) -> None:
        dependency = self.service.execute("CQ-07")
        self.assertFalse(dependency["answer"]["causalClaim"])
        self.assertEqual(dependency["causalStatus"], "dependency-only")

        rd = self.service.execute("CQ-11")
        self.assertFalse(rd["answer"]["causalConclusion"])
        self.assertEqual(rd["answer"]["transferStatus"], "unresolved-cross-design")
        self.assertEqual(rd["authority"]["status"], "approval-required")

    def test_demo_plan_lineage_is_queryable_without_expanding_scope(self) -> None:
        response = self.service.execute(
            "CQ-05", {"planId": "DEMO-PLAN-DEMAND-v1"}
        )
        self.assertEqual(
            response["answer"]["descendantPlanIds"], ["DEMO-PLAN-DEMAND-v2"]
        )

    def test_natural_language_query_uses_the_same_governed_handler(self) -> None:
        direct = self.service.execute("CQ-11")
        routed = self.service.query_text(
            "R&D 소재 변경이 과거 실패 조건을 다시 도입합니까?"
        )
        self.assertEqual(routed["answer"], direct["answer"])
        self.assertEqual(routed["request"]["cqId"], "CQ-11")
        self.assertEqual(
            routed["request"]["routing"]["mode"], "deterministic-catalog"
        )
        self.assertNotEqual(routed["fingerprint"], direct["fingerprint"])

    def test_release_replay_verifies_content_addressed_artifacts(self) -> None:
        response = self.service.execute("CQ-10", {"release": "v0.4.0"})
        self.assertTrue(response["answer"]["replayable"])
        self.assertEqual(response["answer"]["release"], "v0.4.0")
        self.assertGreaterEqual(len(response["answer"]["verifiedArtifactRoles"]), 6)


if __name__ == "__main__":
    unittest.main()
