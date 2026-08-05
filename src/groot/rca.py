"""Deterministic RCA orchestration and replayable evidence-ledger records."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Any, Mapping

from groot.scenario import (
    LockedScenario,
    assess_corrective_options,
    calculate_outcome,
    derive_competency_answers,
    score_affected_scope,
    validate_locked_scenario,
)


LEDGER_SCHEMA_VERSION = "groot-evidence-ledger/0.3.0"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class RcaLedger:
    payload: Mapping[str, Any]
    fingerprint: str

    def canonical_json(self) -> str:
        return json.dumps(
            {**self.payload, "fingerprint": self.fingerprint},
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ) + "\n"


def _canonical_digest(payload: Mapping[str, Any]) -> str:
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return sha256(canonical.encode("utf-8")).hexdigest()


def _model_proposal_from_evaluation(
    model_evaluation: Mapping[str, Any],
) -> dict[str, Any]:
    if model_evaluation["summary"]["gateStatus"] != "passed":
        raise ValueError("RCA ledger requires a passed model evaluation")
    candidates = [
        case
        for case in model_evaluation["cases"]
        if case["kind"] == "rca" and case["passed"]
    ]
    if not candidates:
        raise ValueError("passed model evaluation has no RCA proposal case")
    selected = candidates[0]
    proposal = selected["proposal"]
    return {
        "trustStatus": "untrusted-proposal",
        "requestedModel": model_evaluation["requestedModel"],
        "servedModel": selected["servedModel"],
        "responseSha256": selected["responseSha256"],
        "scopeId": proposal["scopeId"],
        "summaryKo": proposal["summaryKo"],
        "dependencyInterpretation": proposal["dependencyInterpretation"],
        "hypotheses": proposal["hypotheses"],
    }


def build_rca_ledger(
    package: LockedScenario,
    *,
    scenario_manifest_sha256: str,
    model_evaluation: Mapping[str, Any],
    model_evaluation_sha256: str,
) -> RcaLedger:
    if not _SHA256.fullmatch(scenario_manifest_sha256):
        raise ValueError("scenario_manifest_sha256 must be a lowercase SHA-256")
    if not _SHA256.fullmatch(model_evaluation_sha256):
        raise ValueError("model_evaluation_sha256 must be a lowercase SHA-256")
    validate_locked_scenario(package.scenario, package.evaluation)
    scenario = package.scenario
    evaluation = package.evaluation
    observed = calculate_outcome(scenario)
    counterfactuals: list[dict[str, Any]] = []
    for test in scenario["counterfactualTests"]:
        result = calculate_outcome(
            scenario,
            available_material_quantity=test["availableMaterialQuantity"],
        )
        counterfactuals.append(
            {
                "testId": test["testId"],
                "policyValid": test["policyValid"],
                "productionQuantity": result.production_quantity,
                "shipmentQuantity": result.shipment_quantity,
                "gapQuantity": result.gap_quantity,
                "deviationReductionQuantity": (
                    observed.gap_quantity - result.gap_quantity
                ),
            }
        )

    evidence_by_id = {
        evidence["evidenceId"]: evidence for evidence in scenario["evidence"]
    }
    cited_ids = sorted(
        {
            evidence_id
            for claim in evaluation["causalAssessments"]
            for evidence_id in (
                claim["supportingEvidenceIds"] + claim["refutingEvidenceIds"]
            )
        }
    )
    scope_score = score_affected_scope(
        scenario["affectedScope"], evaluation["affectedScope"]
    )
    competency_answers = derive_competency_answers(scenario, evaluation)
    model_proposal = _model_proposal_from_evaluation(model_evaluation)
    expected_scope_id = f"deviation:{scenario['deviation']['deviationId']}"
    if model_proposal["scopeId"] != expected_scope_id:
        raise ValueError("evaluated RCA proposal is not bound to the locked deviation")

    payload: dict[str, Any] = {
        "schemaVersion": LEDGER_SCHEMA_VERSION,
        "assessmentId": "RCA-SOP-2026-W29-001",
        "scenarioId": scenario["scenarioId"],
        "classification": "synthetic",
        "logicalAsOf": scenario["asOf"],
        "deviation": {
            **scenario["deviation"],
            "reproducedProductionQuantity": observed.production_quantity,
            "reproducedShipmentQuantity": observed.shipment_quantity,
            "reproducedGapQuantity": observed.gap_quantity,
        },
        "affectedScope": {
            "expected": evaluation["affectedScope"],
            "reported": scenario["affectedScope"],
            "metrics": asdict(scope_score),
        },
        "planLineage": {
            "activeAtCommitment": competency_answers["CQ-04"]["activePlanId"],
            "descendants": competency_answers["CQ-05"]["descendantPlanIds"],
        },
        "modelProposal": model_proposal,
        "reviewedCausalAssessments": evaluation["causalAssessments"],
        "counterfactualResults": counterfactuals,
        "evidence": [evidence_by_id[evidence_id] for evidence_id in cited_ids],
        "policyDecisions": assess_corrective_options(scenario),
        "unresolvedClaims": evaluation["unresolvedClaims"],
        "finalDecision": {
            **evaluation["finalAssessment"],
            "authorityId": "AUTH-SOP-REVIEW-BOARD",
            "authorityStatus": "not-yet-approved",
            "executed": False,
        },
        "competencyAnswers": competency_answers,
        "provenance": {
            "scenarioManifestSha256": scenario_manifest_sha256,
            "modelEvaluationSha256": model_evaluation_sha256,
            "modelResponseSha256": model_proposal["responseSha256"],
            "artifacts": package.manifest["artifacts"],
        },
    }
    return RcaLedger(payload, _canonical_digest(payload))


def load_json_with_sha256(path: Path) -> tuple[dict[str, Any], str]:
    data = path.read_bytes()
    decoded = json.loads(data)
    if not isinstance(decoded, dict):
        raise ValueError("JSON evidence artifact must be an object")
    return decoded, sha256(data).hexdigest()
