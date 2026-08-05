"""Locked v0.4 R&D material-change risk evaluation over received synthetic data."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from statistics import fmean
from typing import Any, Mapping

from groot.contracts import (
    DecisionEnvelope,
    DecisionStatus,
    EvidenceReference,
    NormRecord,
    NormStatus,
)


RD_SCENARIO_SCHEMA_VERSION = "groot-rd-change-risk/0.4.0"
RD_EVALUATION_SCHEMA_VERSION = "groot-rd-change-risk-evaluation/0.4.0"
RD_MANIFEST_VERSION = "groot-rd-replay-manifest/0.4.0"


@dataclass(frozen=True)
class LockedRdScenario:
    scenario: Mapping[str, Any]
    evaluation: Mapping[str, Any]
    manifest: Mapping[str, Any]
    legacy_root: Path


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _one(rows: list[dict[str, str]], **criteria: str) -> dict[str, str]:
    matches = [
        row
        for row in rows
        if all(row.get(column) == value for column, value in criteria.items())
    ]
    if len(matches) != 1:
        raise ValueError(f"expected exactly one source row for {criteria}")
    return matches[0]


def _warehouse_means(path: Path, lot_id: str) -> dict[str, float]:
    grouped: dict[str, list[float]] = {}
    for row in _rows(path):
        if row["lot_id"] == lot_id:
            grouped.setdefault(row["metric"], []).append(float(row["value"]))
    return {metric: round(fmean(values), 3) for metric, values in grouped.items()}


def derive_change_risk_answer(package: LockedRdScenario) -> dict[str, Any]:
    scenario = package.scenario
    legacy = package.legacy_root / "lab0-semantic-fabric/data"
    proposal = scenario["changeProposal"]
    historical = scenario["historicalCase"]

    plan = _one(
        _rows(legacy / "elisa/plans.csv"),
        plan_id=proposal["planId"],
    )
    if plan["target_design"] != proposal["targetDesignId"]:
        raise ValueError("change proposal target differs from received plan")
    if "고분자량(H2)" not in plan["planned_change"]:
        raise ValueError("received change plan does not contain the H2 condition")

    item = _one(
        _rows(legacy / "mds/item_master.csv"),
        item_code=proposal["itemCode"],
    )
    if (
        item["material_id"] != proposal["materialId"]
        or item["supplier_grade_name"] != proposal["supplierGrade"]
    ):
        raise ValueError("material identity differs from received master data")

    historic_material = _one(
        _rows(legacy / "cdn/build_materials.csv"),
        build_id=historical["buildId"],
        role="양극 바인더",
    )
    if historic_material["item_code"] != proposal["itemCode"]:
        raise ValueError("historical build does not use the proposed item")

    experiment = _one(
        _rows(legacy / "elisa/experiments.csv"),
        exp_id=historical["experimentId"],
    )
    if experiment["verdict"] != "불합격":
        raise ValueError("historical experiment is not a recorded failure")

    means = _warehouse_means(
        legacy / "warehouse/cell_measurements.csv",
        historical["lotId"],
    )
    if means.get("capacity_retention_pct") != historical["meanCapacityRetentionPct"]:
        raise ValueError("warehouse capacity mean differs from scenario")
    if means.get("thickness_change_pct") != historical["meanThicknessChangePct"]:
        raise ValueError("warehouse thickness mean differs from scenario")

    report_path = legacy / "elisa/docs/DOC-2026-0113_고온보존_불합격_원인분석.md"
    report = report_path.read_text(encoding="utf-8")
    for required in ("FC-PV905H", "820ppm", "300ppm", "가스 발생"):
        if required not in report:
            raise ValueError(f"historical report lacks required finding: {required}")

    spec = _one(
        _rows(legacy / "elisa/test_specs.csv"),
        spec_id="SPEC-HT-01",
        version="v3",
    )
    if spec["status"] != "현행":
        raise ValueError("historical test specification is not current")

    evidence_ids = [item["evidenceId"] for item in scenario["evidence"]]
    return {
        "reintroducesHistoricalFailureCondition": True,
        "riskClassification": "historical-condition-match",
        "targetPlanId": proposal["planId"],
        "targetDesignId": proposal["targetDesignId"],
        "historicalDesignId": historical["designId"],
        "historicalExperimentId": historical["experimentId"],
        "matchedConditions": list(scenario["matchedConditions"]),
        "evidenceIds": evidence_ids,
        "causalConclusion": False,
        "transferStatus": "unresolved-cross-design",
        "requiredAction": "targeted-verification-before-approval",
    }


def validate_rd_scenario(package: LockedRdScenario) -> None:
    if package.scenario.get("schemaVersion") != RD_SCENARIO_SCHEMA_VERSION:
        raise ValueError("unsupported R&D scenario schema")
    if package.evaluation.get("schemaVersion") != RD_EVALUATION_SCHEMA_VERSION:
        raise ValueError("unsupported R&D evaluation schema")
    if package.scenario.get("scenarioId") != package.evaluation.get("scenarioId"):
        raise ValueError("R&D scenario and evaluation IDs differ")
    if package.scenario.get("classification") != "synthetic":
        raise ValueError("R&D scenario must be explicitly synthetic")
    if package.evaluation.get("classification") != "synthetic":
        raise ValueError("R&D evaluation must be explicitly synthetic")
    answer = derive_change_risk_answer(package)
    if answer != package.evaluation["CQ-11"]:
        raise ValueError("CQ-11 answer differs from received source evidence")
    if answer["causalConclusion"] is not False:
        raise ValueError("cross-design condition match cannot be a causal conclusion")
    decision = package.evaluation["decision"]
    if decision["status"] != "approval-required":
        raise ValueError("R&D material change must remain approval-required")
    if decision["autonomousExecutionAllowed"] is not False:
        raise ValueError("R&D material change cannot be executed autonomously")


def build_change_decision(package: LockedRdScenario) -> DecisionEnvelope:
    """Reuse evidence, norm, and authority contracts for the R&D decision boundary."""

    legacy_manifest = json.loads(
        (package.legacy_root / "manifest.json").read_text(encoding="utf-8")
    )
    digests = {source["path"]: source["sha256"] for source in legacy_manifest["sources"]}
    evidence = tuple(
        EvidenceReference(
            source_kind=item["kind"],
            locator=item["locator"],
            snapshot_sha256=digests[item["locator"]],
        )
        for item in package.scenario["evidence"]
    )
    # SPEC-HT-01 is evidence of a validated requirement. It is not a signed action
    # authorization, so the model cannot promote it to an active approval norm.
    test_requirement = NormRecord("SPEC-HT-01", "v3", NormStatus.VALIDATED)
    if test_requirement.status is NormStatus.ACTIVE:
        raise ValueError("unsigned test requirement cannot authorize a material change")
    return DecisionEnvelope(
        decision_id=package.evaluation["decision"]["decisionId"],
        status=DecisionStatus.APPROVAL_REQUIRED,
        as_of=datetime.fromisoformat(package.scenario["logicalAsOf"]),
        evidence=evidence,
    )


def load_rd_scenario(
    project_root: Path,
    manifest_path: str = "scenarios/v0.4.0/manifest.json",
) -> LockedRdScenario:
    root = project_root.resolve()
    manifest_file = (root / manifest_path).resolve()
    if not manifest_file.is_relative_to(root):
        raise ValueError("R&D manifest escapes project root")
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    if manifest.get("manifestVersion") != RD_MANIFEST_VERSION:
        raise ValueError("unsupported R&D replay manifest")
    artifacts = manifest["artifacts"]
    by_role = {artifact["role"]: artifact for artifact in artifacts}
    required = {"scenario-input", "locked-ground-truth", "legacy-source-manifest"}
    if set(by_role) != required or len(by_role) != len(artifacts):
        raise ValueError("R&D manifest must contain each required role once")
    resolved: dict[str, Path] = {}
    for role, artifact in by_role.items():
        path = (root / artifact["path"]).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError("R&D replay artifact path is invalid")
        if sha256(path.read_bytes()).hexdigest() != artifact["sha256"]:
            raise ValueError("R&D replay artifact digest mismatch")
        resolved[role] = path

    legacy_root = resolved["legacy-source-manifest"].parent.resolve()
    legacy_manifest = json.loads(
        resolved["legacy-source-manifest"].read_text(encoding="utf-8")
    )
    declared = {source["path"]: source["sha256"] for source in legacy_manifest["sources"]}
    scenario = json.loads(resolved["scenario-input"].read_text(encoding="utf-8"))
    evaluation = json.loads(
        resolved["locked-ground-truth"].read_text(encoding="utf-8")
    )
    for evidence in scenario["evidence"]:
        locator = evidence["locator"]
        if locator not in declared:
            raise ValueError("R&D evidence is not declared by the legacy manifest")
        path = (legacy_root / locator).resolve()
        if not path.is_relative_to(legacy_root):
            raise ValueError("R&D evidence path escapes legacy snapshot")
        if sha256(path.read_bytes()).hexdigest() != declared[locator]:
            raise ValueError("R&D evidence differs from the received snapshot")
    package = LockedRdScenario(scenario, evaluation, manifest, legacy_root)
    validate_rd_scenario(package)
    return package
