from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import unittest

from groot.rca import build_rca_ledger
from groot.scenario import load_locked_scenario


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def passed_model_evaluation() -> dict:
    return {
        "requestedModel": "groot/test-model",
        "summary": {"gateStatus": "passed"},
        "cases": [
            {
                "caseId": "RCA",
                "kind": "rca",
                "passed": True,
                "servedModel": "model.gguf",
                "responseSha256": "c" * 64,
                "proposal": {
                    "scopeId": "deviation:DEV-OTIF-2026-W29-001",
                    "summaryKo": "공급 지연 가설을 수신 기록 근거로 검토합니다.",
                    "dependencyInterpretation": "context-only",
                    "hypotheses": [
                        {
                            "statementKo": "공급 지연 가설입니다.",
                            "claimStatus": "hypothesis",
                            "evidenceLocators": ["EVID-SUP01-RECEIPT"],
                            "counterfactualTestId": "CF-REMOVE-SUP01-DELAY",
                        }
                    ],
                },
            }
        ],
    }


class RcaOrchestrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.package = load_locked_scenario(PROJECT_ROOT)

    def build(self, evaluation: dict | None = None):
        return build_rca_ledger(
            self.package,
            scenario_manifest_sha256="a" * 64,
            model_evaluation=evaluation or passed_model_evaluation(),
            model_evaluation_sha256="b" * 64,
        )

    def test_ledger_replays_scope_lineage_causality_and_counterfactuals(self) -> None:
        ledger = self.build()

        self.assertEqual(ledger.payload["deviation"]["reproducedGapQuantity"], 400)
        self.assertEqual(
            ledger.payload["affectedScope"]["metrics"]["precision"], 1.0
        )
        self.assertEqual(
            ledger.payload["planLineage"]["activeAtCommitment"],
            "SOP-PLAN-2026-W29-v1",
        )
        root = next(
            claim
            for claim in ledger.payload["reviewedCausalAssessments"]
            if claim["classification"] == "root"
        )
        self.assertEqual(root["claimId"], "CAUSE-SUP01-DELAY")
        counterfactual = next(
            item
            for item in ledger.payload["counterfactualResults"]
            if item["testId"] == "CF-REMOVE-SUP01-DELAY"
        )
        self.assertEqual(counterfactual["gapQuantity"], 0)
        self.assertEqual(counterfactual["deviationReductionQuantity"], 400)

    def test_model_hypothesis_never_replaces_the_reviewed_root_cause(self) -> None:
        evaluation = passed_model_evaluation()
        evaluation["cases"][0]["proposal"]["hypotheses"][0]["statementKo"] = (
            "설비 용량이 원인이라는 모델 가설입니다."
        )
        ledger = self.build(evaluation)
        reviewed_root = ledger.payload["finalDecision"]["rootCauseClaimId"]

        self.assertEqual(reviewed_root, "CAUSE-SUP01-DELAY")
        self.assertEqual(
            ledger.payload["modelProposal"]["trustStatus"],
            "untrusted-proposal",
        )

    def test_policy_valid_option_still_requires_human_authority(self) -> None:
        ledger = self.build()
        decisions = {
            item["optionId"]: item for item in ledger.payload["policyDecisions"]
        }
        self.assertEqual(
            decisions["OPT-EXPEDITE-SUP01-300KG"]["status"],
            "eligible-for-human-approval",
        )
        self.assertEqual(
            decisions["OPT-USE-SUP02-400KG"]["status"],
            "rejected",
        )
        self.assertEqual(
            ledger.payload["finalDecision"]["authorityStatus"],
            "not-yet-approved",
        )
        self.assertFalse(ledger.payload["finalDecision"]["executed"])

    def test_ledger_is_deterministic_for_the_same_release_inputs(self) -> None:
        first = self.build()
        second = self.build()
        self.assertEqual(first.fingerprint, second.fingerprint)
        self.assertEqual(first.canonical_json(), second.canonical_json())

    def test_failed_model_evaluation_cannot_enter_the_ledger(self) -> None:
        evaluation = deepcopy(passed_model_evaluation())
        evaluation["summary"]["gateStatus"] = "failed"
        with self.assertRaisesRegex(ValueError, "passed model evaluation"):
            self.build(evaluation)

    def test_committed_release_ledger_is_exactly_reproducible(self) -> None:
        model_path = (
            PROJECT_ROOT / "llm/evaluations/2026-08-05-v0.3.0-release.json"
        )
        model_evaluation = json.loads(model_path.read_text(encoding="utf-8"))
        scenario_manifest = PROJECT_ROOT / "scenarios/v0.3.0/manifest.json"
        ledger = build_rca_ledger(
            self.package,
            scenario_manifest_sha256=sha256(
                scenario_manifest.read_bytes()
            ).hexdigest(),
            model_evaluation=model_evaluation,
            model_evaluation_sha256=sha256(model_path.read_bytes()).hexdigest(),
        )
        committed = json.loads(
            (
                PROJECT_ROOT / "evidence-ledger/v0.3.0/assessment.json"
            ).read_text(encoding="utf-8")
        )

        self.assertEqual({**ledger.payload, "fingerprint": ledger.fingerprint}, committed)
        self.assertEqual(committed["finalDecision"]["executed"], False)


if __name__ == "__main__":
    unittest.main()
