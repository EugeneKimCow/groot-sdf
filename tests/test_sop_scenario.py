from __future__ import annotations

from copy import deepcopy
import hashlib
from pathlib import Path
import unittest

from groot.scenario import (
    assess_corrective_options,
    calculate_outcome,
    derive_competency_answers,
    load_locked_scenario,
    score_affected_scope,
    validate_locked_scenario,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = PROJECT_ROOT / "scenarios/v0.3.0/manifest.json"
EXPECTED_MANIFEST_SHA256 = (
    "4d62be0a5e05121b6626a31d18b906bc6a4e486c6e54efde386b76a2d9d6ca70"
)


class LockedSopScenarioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.package = load_locked_scenario(PROJECT_ROOT)

    def test_replay_manifest_is_locked(self) -> None:
        self.assertEqual(
            hashlib.sha256(MANIFEST_PATH.read_bytes()).hexdigest(),
            EXPECTED_MANIFEST_SHA256,
        )

    def test_observed_outcome_reproduces_the_locked_deviation(self) -> None:
        outcome = calculate_outcome(self.package.scenario)
        self.assertEqual(outcome.production_quantity, 600)
        self.assertEqual(outcome.shipment_quantity, 600)
        self.assertEqual(outcome.gap_quantity, 400)

    def test_removing_the_supplier_delay_eliminates_the_deviation(self) -> None:
        outcome = calculate_outcome(
            self.package.scenario,
            available_material_quantity=1000,
        )
        self.assertEqual(outcome.production_quantity, 1000)
        self.assertEqual(outcome.shipment_quantity, 1000)
        self.assertEqual(outcome.gap_quantity, 0)

    def test_affected_scope_has_perfect_locked_fixture_score(self) -> None:
        score = score_affected_scope(
            self.package.scenario["affectedScope"],
            self.package.evaluation["affectedScope"],
        )
        self.assertEqual(score.precision, 1.0)
        self.assertEqual(score.recall, 1.0)
        self.assertEqual(score.true_positives, 4)

    def test_scope_score_reports_missing_and_extraneous_members(self) -> None:
        predicted = deepcopy(self.package.scenario["affectedScope"])
        predicted["products"] = []
        predicted["plants"].append("PLANT-NOT-AFFECTED")
        score = score_affected_scope(
            predicted,
            self.package.evaluation["affectedScope"],
        )
        self.assertEqual(score.true_positives, 3)
        self.assertEqual(score.false_positives, 1)
        self.assertEqual(score.false_negatives, 1)
        self.assertEqual(score.precision, 0.75)
        self.assertEqual(score.recall, 0.75)

    def test_numerically_best_but_unqualified_option_is_rejected(self) -> None:
        decisions = {
            item["optionId"]: item
            for item in assess_corrective_options(self.package.scenario)
        }
        rejected = decisions["OPT-USE-SUP02-400KG"]
        self.assertEqual(rejected["estimatedResidualGapQuantity"], 0)
        self.assertEqual(rejected["status"], "rejected")
        self.assertEqual(rejected["reason"], "supplier-qualification-on-hold")

    def test_locked_competency_answers_are_derived_from_inputs(self) -> None:
        self.assertEqual(
            derive_competency_answers(
                self.package.scenario,
                self.package.evaluation,
            ),
            self.package.evaluation["competencyAnswers"],
        )

    def test_document_evidence_is_bound_to_the_received_legacy_manifest(self) -> None:
        evidence = next(
            item
            for item in self.package.scenario["evidence"]
            if item["evidenceId"] == "EVID-SUP02-QUALIFICATION-HOLD"
        )
        legacy_artifact = next(
            item
            for item in self.package.manifest["artifacts"]
            if item["role"] == "legacy-source-manifest"
        )
        self.assertEqual(
            legacy_artifact["sha256"],
            "561aeca265139e3bc4c8518cada496d45d200d64bfb366c065c9194b29cf26fc",
        )
        self.assertEqual(
            evidence["sourceSha256"],
            "47d7dc534438f5395e4cb16ecbfbd2335bef273fb507d97714a367d1f5bd4b6a",
        )

    def test_graph_path_alone_cannot_be_promoted_to_root_cause(self) -> None:
        evaluation = deepcopy(self.package.evaluation)
        root = next(
            claim
            for claim in evaluation["causalAssessments"]
            if claim["classification"] == "root"
        )
        root["supportingEvidenceIds"] = ["EVID-SUPPLY-DEPENDENCY-PATH"]
        with self.assertRaisesRegex(ValueError, "graph dependency alone"):
            validate_locked_scenario(self.package.scenario, evaluation)

    def test_supported_root_cause_requires_a_material_counterfactual(self) -> None:
        scenario = deepcopy(self.package.scenario)
        delay_test = next(
            test
            for test in scenario["counterfactualTests"]
            if test["testId"] == "CF-REMOVE-SUP01-DELAY"
        )
        delay_test["availableMaterialQuantity"] = 600
        delay_test["expectedProductionQuantity"] = 600
        delay_test["expectedShipmentQuantity"] = 600
        delay_test["expectedGapQuantity"] = 400
        with self.assertRaisesRegex(ValueError, "materially reduce"):
            validate_locked_scenario(scenario, self.package.evaluation)

    def test_golden_policy_status_cannot_waive_the_external_gate(self) -> None:
        evaluation = deepcopy(self.package.evaluation)
        rejected = next(
            option
            for option in evaluation["optionDecisions"]
            if option["optionId"] == "OPT-USE-SUP02-400KG"
        )
        rejected["status"] = "eligible-for-human-approval"
        with self.assertRaisesRegex(ValueError, "deterministic policy gates"):
            validate_locked_scenario(self.package.scenario, evaluation)


if __name__ == "__main__":
    unittest.main()
