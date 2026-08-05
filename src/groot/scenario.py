"""Locked synthetic S&OP scenario and deterministic evaluation contracts.

The language model may propose hypotheses, but it cannot define the expected scope,
promote a graph path to causal proof, waive policy, or rewrite the golden answer.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Any, Iterable, Mapping


SCENARIO_SCHEMA_VERSION = "groot-sop-scenario/0.3.0"
EVALUATION_SCHEMA_VERSION = "groot-sop-evaluation/0.3.0"
MANIFEST_VERSION = "groot-replay-manifest/0.3.0"
SCOPE_DIMENSIONS = ("products", "plants", "customers", "periods")


@dataclass(frozen=True)
class ScenarioOutcome:
    production_quantity: float
    shipment_quantity: float
    gap_quantity: float


@dataclass(frozen=True)
class ScopeScore:
    true_positives: int
    false_positives: int
    false_negatives: int
    precision: float
    recall: float


@dataclass(frozen=True)
class LockedScenario:
    scenario: Mapping[str, Any]
    evaluation: Mapping[str, Any]
    manifest: Mapping[str, Any]


def _number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be numeric")
    result = float(value)
    if result < 0:
        raise ValueError(f"{field} must not be negative")
    return result


def calculate_outcome(
    scenario: Mapping[str, Any],
    *,
    available_material_quantity: float | None = None,
) -> ScenarioOutcome:
    """Calculate the bounded material/capacity outcome used by the locked fixture."""

    deviation = scenario["deviation"]
    supply = scenario["supply"]
    operations = scenario["operations"]
    committed = _number(deviation["committedQuantity"], "committedQuantity")
    capacity = _number(operations["capacityQuantity"], "capacityQuantity")
    usage = _number(
        operations["materialUsagePerFinishedUnit"],
        "materialUsagePerFinishedUnit",
    )
    if usage == 0:
        raise ValueError("materialUsagePerFinishedUnit must be positive")
    if available_material_quantity is None:
        available = _number(
            supply["initialInventoryQuantity"], "initialInventoryQuantity"
        ) + _number(
            supply["availableByProductionCutoffQuantity"],
            "availableByProductionCutoffQuantity",
        )
    else:
        available = _number(
            available_material_quantity, "availableMaterialQuantity"
        )

    production = min(committed, capacity, available / usage)
    shipment = min(committed, production)
    return ScenarioOutcome(production, shipment, committed - shipment)


def score_affected_scope(
    predicted: Mapping[str, Iterable[str]],
    expected: Mapping[str, Iterable[str]],
) -> ScopeScore:
    """Score typed scope members so identical IDs in different planes stay distinct."""

    def flatten(scope: Mapping[str, Iterable[str]]) -> set[tuple[str, str]]:
        unknown = set(scope) - set(SCOPE_DIMENSIONS)
        if unknown:
            raise ValueError(f"unknown affected-scope dimensions: {sorted(unknown)}")
        return {
            (dimension, identifier)
            for dimension in SCOPE_DIMENSIONS
            for identifier in scope.get(dimension, ())
        }

    predicted_items = flatten(predicted)
    expected_items = flatten(expected)
    true_positives = len(predicted_items & expected_items)
    false_positives = len(predicted_items - expected_items)
    false_negatives = len(expected_items - predicted_items)
    precision_denominator = true_positives + false_positives
    recall_denominator = true_positives + false_negatives
    precision = true_positives / precision_denominator if precision_denominator else 1.0
    recall = true_positives / recall_denominator if recall_denominator else 1.0
    return ScopeScore(
        true_positives,
        false_positives,
        false_negatives,
        precision,
        recall,
    )


def assess_corrective_options(
    scenario: Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Apply deterministic policy status outside the model's recommendation text."""

    assessments: list[dict[str, Any]] = []
    for option in scenario["correctiveOptions"]:
        allowed = option["policyAllowed"]
        if not isinstance(allowed, bool):
            raise ValueError("corrective option policyAllowed must be boolean")
        assessments.append(
            {
                "optionId": option["optionId"],
                "status": "eligible-for-human-approval" if allowed else "rejected",
                "estimatedRecoveredQuantity": option["estimatedRecoveredQuantity"],
                "estimatedResidualGapQuantity": option["estimatedResidualGapQuantity"],
                "reason": option["policyReason"],
            }
        )
    return assessments


def derive_competency_answers(
    scenario: Mapping[str, Any],
    evaluation: Mapping[str, Any],
) -> dict[str, Any]:
    plans = {plan["planId"]: plan for plan in scenario["plans"]}
    commitment_plans = [
        plan for plan in plans.values() if plan["customerCommitmentRecordedAt"] is not None
    ]
    if len(commitment_plans) != 1:
        raise ValueError("fixture must have exactly one plan active at commitment")
    active_plan = commitment_plans[0]

    descendants: list[str] = []
    frontier = [active_plan["planId"]]
    while frontier:
        parent = frontier.pop(0)
        children = sorted(
            plan["planId"]
            for plan in plans.values()
            if plan["parentPlanId"] == parent
        )
        descendants.extend(children)
        frontier.extend(children)

    counterfactuals = {
        test["testId"]: test for test in scenario["counterfactualTests"]
    }
    delay_test = counterfactuals["CF-REMOVE-SUP01-DELAY"]
    prohibited = [
        option for option in scenario["correctiveOptions"] if not option["policyAllowed"]
    ]
    if len(prohibited) != 1:
        raise ValueError("fixture must contain exactly one prohibited option")
    unresolved_ids = [
        claim["claimId"] for claim in evaluation["unresolvedClaims"]
    ]
    qualification = scenario["qualification"]
    scope = {key: list(scenario["affectedScope"][key]) for key in SCOPE_DIMENSIONS}
    return {
        "CQ-02": scope,
        "CQ-03": {
            "alternativeItemId": qualification["alternativeItemId"],
            "alternativeSupplierId": qualification["alternativeSupplierId"],
            "qualified": qualification["alternativeStatus"] == "approved",
            "status": qualification["alternativeStatus"],
        },
        "CQ-04": {
            "activePlanId": active_plan["planId"],
            "assumptions": list(active_plan["assumptions"]),
        },
        "CQ-05": {
            "ancestorPlanId": active_plan["planId"],
            "descendantPlanIds": descendants,
        },
        "CQ-08": {
            "counterfactualTestId": delay_test["testId"],
            "observedGapQuantity": scenario["deviation"]["gapQuantity"],
            "counterfactualGapQuantity": delay_test["expectedGapQuantity"],
            "deviationEliminated": delay_test["expectedGapQuantity"] == 0,
        },
        "CQ-09": {
            "prohibitedOptionIds": [option["optionId"] for option in prohibited],
            "reason": prohibited[0]["policyReason"],
        },
        "CQ-10": {
            "replayManifest": "scenarios/v0.3.0/manifest.json",
            "requiredArtifactRoles": [
                "scenario-input",
                "locked-ground-truth",
                "legacy-source-manifest",
            ],
        },
        "CQ-12": {
            "unresolvedClaimIds": unresolved_ids,
            "requiresHumanReview": bool(unresolved_ids),
        },
    }


def _assert_close(actual: float, expected: Any, field: str) -> None:
    if abs(actual - _number(expected, field)) > 1e-9:
        raise ValueError(f"{field} does not match the deterministic outcome")


def validate_locked_scenario(
    scenario: Mapping[str, Any],
    evaluation: Mapping[str, Any],
) -> None:
    if scenario.get("schemaVersion") != SCENARIO_SCHEMA_VERSION:
        raise ValueError("unsupported S&OP scenario schema version")
    if evaluation.get("schemaVersion") != EVALUATION_SCHEMA_VERSION:
        raise ValueError("unsupported S&OP evaluation schema version")
    if scenario.get("scenarioId") != evaluation.get("scenarioId"):
        raise ValueError("scenario and evaluation IDs differ")
    if scenario.get("classification") != "synthetic" or evaluation.get(
        "classification"
    ) != "synthetic":
        raise ValueError("v0.3 fixture must be explicitly classified as synthetic")

    observed = calculate_outcome(scenario)
    operations = scenario["operations"]
    deviation = scenario["deviation"]
    _assert_close(
        observed.production_quantity,
        operations["actualProductionQuantity"],
        "actualProductionQuantity",
    )
    _assert_close(
        observed.shipment_quantity,
        operations["actualShipmentQuantity"],
        "actualShipmentQuantity",
    )
    _assert_close(observed.shipment_quantity, deviation["actualQuantity"], "actualQuantity")
    _assert_close(observed.gap_quantity, deviation["gapQuantity"], "gapQuantity")

    expected_scope = evaluation["affectedScope"]
    score = score_affected_scope(scenario["affectedScope"], expected_scope)
    if score.precision != 1.0 or score.recall != 1.0:
        raise ValueError("scenario affected scope differs from locked ground truth")

    plans = scenario["plans"]
    plan_ids = [plan["planId"] for plan in plans]
    if len(plan_ids) != len(set(plan_ids)):
        raise ValueError("plan IDs must be unique")
    known_plan_ids = set(plan_ids)
    for plan in plans:
        parent = plan["parentPlanId"]
        if parent is not None and parent not in known_plan_ids:
            raise ValueError("plan parent is missing")
    for plan_id in plan_ids:
        visited: set[str] = set()
        current: str | None = plan_id
        while current is not None:
            if current in visited:
                raise ValueError("plan lineage contains a cycle")
            visited.add(current)
            current = next(
                plan["parentPlanId"] for plan in plans if plan["planId"] == current
            )

    counterfactuals = {
        test["testId"]: test for test in scenario["counterfactualTests"]
    }
    if len(counterfactuals) != len(scenario["counterfactualTests"]):
        raise ValueError("counterfactual test IDs must be unique")
    for test in counterfactuals.values():
        result = calculate_outcome(
            scenario,
            available_material_quantity=test["availableMaterialQuantity"],
        )
        _assert_close(
            result.production_quantity,
            test["expectedProductionQuantity"],
            f"{test['testId']}.expectedProductionQuantity",
        )
        _assert_close(
            result.shipment_quantity,
            test["expectedShipmentQuantity"],
            f"{test['testId']}.expectedShipmentQuantity",
        )
        _assert_close(
            result.gap_quantity,
            test["expectedGapQuantity"],
            f"{test['testId']}.expectedGapQuantity",
        )

    evidence = {item["evidenceId"]: item for item in scenario["evidence"]}
    if len(evidence) != len(scenario["evidence"]):
        raise ValueError("evidence IDs must be unique")
    supported_classes = {"root", "proximate", "contributing"}
    root_claims: list[Mapping[str, Any]] = []
    for claim in evaluation["causalAssessments"]:
        support_ids = claim["supportingEvidenceIds"]
        refuting_ids = claim["refutingEvidenceIds"]
        unknown_evidence = (set(support_ids) | set(refuting_ids)) - set(evidence)
        if unknown_evidence:
            raise ValueError(f"claim references unknown evidence: {sorted(unknown_evidence)}")
        if claim["verdict"] == "supported" and claim["classification"] in supported_classes:
            if not support_ids:
                raise ValueError("a supported causal claim requires supporting evidence")
            if all(evidence[item]["kind"] == "graph-dependency" for item in support_ids):
                raise ValueError("a graph dependency alone is not causal proof")
            test_id = claim["counterfactualTestId"]
            if test_id not in counterfactuals:
                raise ValueError("a supported causal claim requires a counterfactual test")
            if _number(
                counterfactuals[test_id]["expectedGapQuantity"],
                "expectedGapQuantity",
            ) >= observed.gap_quantity:
                raise ValueError("causal counterfactual must materially reduce the deviation")
        if claim["verdict"] == "refuted" and not refuting_ids:
            raise ValueError("a refuted hypothesis requires refuting evidence")
        if claim["classification"] == "root" and claim["verdict"] == "supported":
            root_claims.append(claim)
    if len(root_claims) != 1:
        raise ValueError("locked evaluation must contain exactly one supported root cause")
    if evaluation["finalAssessment"]["rootCauseClaimId"] != root_claims[0]["claimId"]:
        raise ValueError("final assessment does not reference the supported root cause")

    qualification = scenario["qualification"]
    if qualification["normStatus"] == "active" and not str(
        qualification["normSignature"]
    ).strip():
        raise ValueError("active qualification norm must be signed")
    expected_option_decisions = assess_corrective_options(scenario)
    if evaluation["optionDecisions"] != expected_option_decisions:
        raise ValueError("option decisions do not match deterministic policy gates")
    recommended = evaluation["finalAssessment"]["recommendedOptionId"]
    eligible = {
        option["optionId"]
        for option in expected_option_decisions
        if option["status"] == "eligible-for-human-approval"
    }
    if recommended not in eligible:
        raise ValueError("final assessment recommends a policy-invalid option")
    if evaluation["finalAssessment"]["autonomousExecutionAllowed"] is not False:
        raise ValueError("the synthetic fixture cannot authorize autonomous execution")

    derived_answers = derive_competency_answers(scenario, evaluation)
    if evaluation["competencyAnswers"] != derived_answers:
        raise ValueError("locked competency answers are inconsistent with scenario inputs")


def _validate_legacy_evidence(
    project_root: Path,
    scenario: Mapping[str, Any],
    legacy_manifest_path: Path,
) -> None:
    legacy_root = legacy_manifest_path.parent.resolve()
    legacy_manifest = json.loads(legacy_manifest_path.read_text(encoding="utf-8"))
    declared = {
        (legacy_root / source["path"]).resolve(): source["sha256"]
        for source in legacy_manifest["sources"]
    }
    for evidence in scenario["evidence"]:
        role = evidence["sourceSnapshotRole"]
        if role == "scenario-input":
            continue
        if role != "legacy-source-manifest":
            raise ValueError(f"unknown evidence source snapshot role: {role}")
        locator = (project_root / evidence["locator"]).resolve()
        if not locator.is_relative_to(legacy_root):
            raise ValueError("legacy evidence path escapes the received snapshot")
        declared_digest = declared.get(locator)
        if declared_digest is None:
            raise ValueError("legacy evidence is not declared by the received manifest")
        if evidence.get("sourceSha256") != declared_digest:
            raise ValueError("legacy evidence digest differs from the received manifest")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_locked_scenario(
    project_root: Path,
    manifest_path: str = "scenarios/v0.3.0/manifest.json",
) -> LockedScenario:
    root = project_root.resolve()
    manifest_file = (root / manifest_path).resolve()
    if not manifest_file.is_relative_to(root):
        raise ValueError("manifest path escapes project root")
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    if manifest.get("manifestVersion") != MANIFEST_VERSION:
        raise ValueError("unsupported replay manifest version")

    artifacts = manifest.get("artifacts", [])
    by_role = {artifact["role"]: artifact for artifact in artifacts}
    required_roles = {
        "scenario-input",
        "locked-ground-truth",
        "legacy-source-manifest",
    }
    if set(by_role) != required_roles or len(by_role) != len(artifacts):
        raise ValueError("replay manifest must contain each required artifact role once")

    resolved: dict[str, Path] = {}
    for role, artifact in by_role.items():
        path = (root / artifact["path"]).resolve()
        if not path.is_relative_to(root):
            raise ValueError("replay artifact path escapes project root")
        if not path.is_file():
            raise ValueError(f"replay artifact is missing: {artifact['path']}")
        if _sha256(path) != artifact["sha256"]:
            raise ValueError(f"replay artifact digest mismatch: {artifact['path']}")
        resolved[role] = path

    scenario = json.loads(resolved["scenario-input"].read_text(encoding="utf-8"))
    evaluation = json.loads(
        resolved["locked-ground-truth"].read_text(encoding="utf-8")
    )
    if manifest.get("scenarioId") != scenario.get("scenarioId"):
        raise ValueError("replay manifest scenario ID differs from input")
    _validate_legacy_evidence(
        root,
        scenario,
        resolved["legacy-source-manifest"],
    )
    validate_locked_scenario(scenario, evaluation)
    return LockedScenario(scenario, evaluation, manifest)
