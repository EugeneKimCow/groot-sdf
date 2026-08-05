from copy import deepcopy
import hashlib
from pathlib import Path
import unittest

from groot.rd import (
    build_change_decision,
    derive_change_risk_answer,
    load_rd_scenario,
    validate_rd_scenario,
)
from groot.retrieval import build_document_index
from groot.typedb_rd import RdTypeDBRepository


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_MANIFEST_SHA256 = (
    "4c07b95d52f368ed7b044ba118fc0c4116bdad077542cdf6ebd4082a476be617"
)


class RdChangeRiskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.package = load_rd_scenario(PROJECT_ROOT)

    def test_replay_manifest_is_locked(self) -> None:
        manifest = PROJECT_ROOT / "scenarios/v0.4.0/manifest.json"
        self.assertEqual(
            hashlib.sha256(manifest.read_bytes()).hexdigest(),
            EXPECTED_MANIFEST_SHA256,
        )

    def test_cq_11_flags_condition_match_without_cross_design_causal_claim(self) -> None:
        answer = derive_change_risk_answer(self.package)
        self.assertTrue(answer["reintroducesHistoricalFailureCondition"])
        self.assertEqual(answer["riskClassification"], "historical-condition-match")
        self.assertFalse(answer["causalConclusion"])
        self.assertEqual(answer["transferStatus"], "unresolved-cross-design")
        self.assertEqual(
            answer["requiredAction"], "targeted-verification-before-approval"
        )

    def test_warehouse_aggregates_reproduce_historical_failure(self) -> None:
        outcome = self.package.evaluation["historicalOutcome"]
        self.assertEqual(outcome["meanCapacityRetentionPct"], 92.1)
        self.assertLess(
            outcome["meanCapacityRetentionPct"],
            outcome["capacityRetentionRequirementPct"],
        )
        self.assertEqual(outcome["meanThicknessChangePct"], 9.6)
        self.assertGreater(
            outcome["meanThicknessChangePct"], outcome["thicknessChangeLimitPct"]
        )
        self.assertEqual(outcome["verdict"], "fail")

    def test_vector_projection_retrieves_expected_document(self) -> None:
        index = build_document_index(self.package.legacy_root)
        expectation = self.package.evaluation["retrievalExpectation"]
        result = index.search(expectation["query"])[0]
        self.assertEqual(result.document_id, expectation["topDocumentId"])

    def test_golden_answer_cannot_promote_condition_match_to_causal_conclusion(self) -> None:
        evaluation = deepcopy(self.package.evaluation)
        evaluation["CQ-11"]["causalConclusion"] = True
        altered = type(self.package)(
            self.package.scenario,
            evaluation,
            self.package.manifest,
            self.package.legacy_root,
        )
        with self.assertRaisesRegex(ValueError, "differs from received source evidence"):
            validate_rd_scenario(altered)

    def test_change_remains_outside_autonomous_authority(self) -> None:
        decision = self.package.evaluation["decision"]
        self.assertEqual(decision["status"], "approval-required")
        self.assertFalse(decision["autonomousExecutionAllowed"])

        envelope = build_change_decision(self.package)
        self.assertEqual(envelope.status.value, "approval-required")
        self.assertEqual(len(envelope.evidence), 7)
        self.assertTrue(
            all(len(reference.snapshot_sha256) == 64 for reference in envelope.evidence)
        )

    def test_typedb_projection_keeps_cross_design_match_non_causal(self) -> None:
        query = RdTypeDBRepository._insert_query(self.package)
        self.assertIn('has rid "MDS-MAT-0007"', query)
        self.assertIn('has status "unresolved-cross-design"', query)
        self.assertIn("has causal-conclusion false", query)
        self.assertIn('has status "approval-required"', query)


if __name__ == "__main__":
    unittest.main()
