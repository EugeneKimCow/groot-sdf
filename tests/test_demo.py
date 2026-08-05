from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import unittest

from groot.demo import load_demo_dataset, validate_demo_dataset
from groot.typedb_demo import DemoTypeDBRepository


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_DEMO_MANIFEST_SHA256 = (
    "8b7163a0c0db302d7b342a726ae973787dd581c2f57ff099d20dca0cbad04e0c"
)


class DemoDatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dataset = load_demo_dataset(PROJECT_ROOT)

    def test_demo_spans_multiple_plans_and_decision_states(self) -> None:
        payload = self.dataset.payload
        self.assertEqual(len(payload["planningCases"]), 4)
        self.assertEqual(len(payload["engineeringCases"]), 3)
        self.assertEqual(len(payload["planVersions"]), 6)
        self.assertEqual(
            {case["reviewStatus"] for case in payload["planningCases"]},
            {"reviewed", "unreviewed"},
        )

    def test_demo_manifest_is_release_locked(self) -> None:
        manifest_path = PROJECT_ROOT / "demo/v0.5.0/manifest.json"
        self.assertEqual(
            sha256(manifest_path.read_bytes()).hexdigest(),
            EXPECTED_DEMO_MANIFEST_SHA256,
        )

    def test_every_operational_gap_is_reproducible(self) -> None:
        for case in self.dataset.payload["planningCases"]:
            self.assertEqual(
                case["gapQuantity"],
                case["committedQuantity"] - case["shipmentQuantity"],
            )
            self.assertLessEqual(
                case["productionQuantity"],
                min(case["availableMaterialQuantity"], case["capacityQuantity"]),
            )

    def test_unreviewed_cases_do_not_invent_reviewed_evidence_or_causality(self) -> None:
        planning = self.dataset.payload["planningCases"]
        self.assertTrue(
            all(
                case["reviewedAssessmentRef"] is None
                for case in planning
                if case["reviewStatus"] == "unreviewed"
            )
        )
        engineering = self.dataset.payload["engineeringCases"]
        self.assertTrue(all(case["causalConclusion"] is False for case in engineering))

    def test_invalid_operational_gap_fails_closed(self) -> None:
        altered = deepcopy(self.dataset.payload)
        altered["planningCases"][0]["gapQuantity"] = 0
        with self.assertRaisesRegex(ValueError, "gap is inconsistent"):
            validate_demo_dataset(altered)

    def test_cross_design_causality_cannot_be_promoted_in_demo_data(self) -> None:
        altered = deepcopy(self.dataset.payload)
        altered["engineeringCases"][0]["causalConclusion"] = True
        with self.assertRaisesRegex(ValueError, "cannot assert causality"):
            validate_demo_dataset(altered)

    def test_typedb_demo_projection_contains_no_causal_assessment(self) -> None:
        query = DemoTypeDBRepository._insert_query(
            self.dataset, manifest_sha256="a" * 64
        )
        self.assertIn('has status "unreviewed"', query)
        self.assertIn("plan-supersession", query)
        self.assertNotIn("causal-assessment", query)
        self.assertNotIn("change-risk", query)


if __name__ == "__main__":
    unittest.main()
