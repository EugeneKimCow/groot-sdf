from copy import deepcopy
from pathlib import Path
import unittest

from groot.reuse import load_reuse_evaluation, validate_reuse_evaluation


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class ContractReuseEvaluationTests(unittest.TestCase):
    def test_all_required_contract_families_are_reused_and_measured(self) -> None:
        evaluation = load_reuse_evaluation(PROJECT_ROOT)
        metrics = evaluation["metrics"]
        self.assertEqual(metrics["reusedRequiredContractFamilies"], 5)
        self.assertEqual(metrics["requiredContractReuseRate"], 1.0)
        self.assertEqual(metrics["newCapabilities"], 2)
        self.assertEqual(metrics["overallReuseRate"], 0.714286)

    def test_reuse_rate_cannot_drift_from_declared_capabilities(self) -> None:
        evaluation = load_reuse_evaluation(PROJECT_ROOT)
        altered = deepcopy(evaluation)
        altered["metrics"]["overallReuseRate"] = 1.0
        with self.assertRaisesRegex(ValueError, "metrics do not match"):
            validate_reuse_evaluation(PROJECT_ROOT, altered)

    def test_missing_required_contract_family_fails_closed(self) -> None:
        evaluation = load_reuse_evaluation(PROJECT_ROOT)
        altered = deepcopy(evaluation)
        altered["requiredContractFamilies"].pop()
        with self.assertRaisesRegex(ValueError, "families are incomplete"):
            validate_reuse_evaluation(PROJECT_ROOT, altered)


if __name__ == "__main__":
    unittest.main()
