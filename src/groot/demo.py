"""Manifest-verified v0.5 synthetic demo data and PostgreSQL loader."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Mapping


DEMO_SCHEMA_VERSION = "groot-demo-dataset/0.5.0"
DEMO_MANIFEST_VERSION = "groot-demo-manifest/0.5.0"


@dataclass(frozen=True)
class DemoDataset:
    payload: Mapping[str, Any]
    manifest: Mapping[str, Any]

    @property
    def dataset_id(self) -> str:
        return str(self.payload["datasetId"])


def validate_demo_dataset(payload: Mapping[str, Any]) -> None:
    if payload.get("schemaVersion") != DEMO_SCHEMA_VERSION:
        raise ValueError("unsupported demo dataset schema")
    if payload.get("classification") != "synthetic":
        raise ValueError("demo dataset must be explicitly synthetic")
    dimensions = payload["dimensions"]
    dimension_keys = {
        "suppliers": "supplierId",
        "materials": "materialId",
        "products": "productId",
        "plants": "plantId",
        "customers": "customerId",
    }
    allowed: dict[str, set[str]] = {}
    for collection, key in dimension_keys.items():
        identifiers = [str(item[key]) for item in dimensions[collection]]
        if not identifiers or len(identifiers) != len(set(identifiers)):
            raise ValueError(f"demo {collection} identifiers must be unique")
        allowed[collection] = set(identifiers)

    plans = payload["planVersions"]
    plan_ids = [str(plan["planId"]) for plan in plans]
    if len(plan_ids) != len(set(plan_ids)):
        raise ValueError("demo plan IDs must be unique")
    known_plans = set(plan_ids)
    for plan in plans:
        parent = plan["parentPlanId"]
        if parent is not None and parent not in known_plans:
            raise ValueError("demo plan parent is unknown")
        if not plan["assumptions"]:
            raise ValueError("demo plan requires explicit assumptions")

    scenario_ids: list[str] = []
    for case in payload["planningCases"]:
        scenario_ids.append(str(case["scenarioId"]))
        if case["planId"] not in known_plans:
            raise ValueError("planning case references an unknown plan")
        mappings = {
            "supplierId": "suppliers",
            "materialId": "materials",
            "productId": "products",
            "plantId": "plants",
            "customerId": "customers",
        }
        if any(case[field] not in allowed[group] for field, group in mappings.items()):
            raise ValueError("planning case references an unknown dimension")
        expected_gap = case["committedQuantity"] - case["shipmentQuantity"]
        if case["gapQuantity"] != expected_gap:
            raise ValueError("planning case gap is inconsistent")
        if case["productionQuantity"] > min(
            case["availableMaterialQuantity"], case["capacityQuantity"]
        ):
            raise ValueError("planning case production exceeds a hard limit")
        reviewed = case["reviewStatus"] == "reviewed"
        if reviewed != (case["reviewedAssessmentRef"] is not None):
            raise ValueError("reviewed planning case requires reviewed evidence")
    if len(scenario_ids) != len(set(scenario_ids)):
        raise ValueError("demo planning scenario IDs must be unique")

    change_ids: list[str] = []
    for case in payload["engineeringCases"]:
        change_ids.append(str(case["changeId"]))
        if case["materialId"] not in allowed["materials"]:
            raise ValueError("engineering case references an unknown material")
        if case["causalConclusion"] is not False:
            raise ValueError("demo engineering cases cannot assert causality")
        reviewed = case["reviewStatus"] == "reviewed"
        if reviewed != (case["reviewedAssessmentRef"] is not None):
            raise ValueError("reviewed engineering case requires reviewed evidence")
    if len(change_ids) != len(set(change_ids)):
        raise ValueError("demo engineering change IDs must be unique")


def load_demo_dataset(
    project_root: Path,
    manifest_path: str = "demo/v0.5.0/manifest.json",
) -> DemoDataset:
    root = project_root.resolve()
    path = (root / manifest_path).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("demo manifest path is invalid")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("manifestVersion") != DEMO_MANIFEST_VERSION:
        raise ValueError("unsupported demo manifest schema")
    artifacts = manifest.get("artifacts", [])
    roles = [artifact["role"] for artifact in artifacts]
    if len(roles) != len(set(roles)) or set(roles) != {
        "demo-data",
        "flow-definition",
        "expected-results",
        "query-catalog",
        "parent-release-manifest",
    }:
        raise ValueError("demo manifest artifact roles are invalid")
    resolved: dict[str, Path] = {}
    for artifact in artifacts:
        artifact_path = (root / artifact["path"]).resolve()
        if not artifact_path.is_relative_to(root) or not artifact_path.is_file():
            raise ValueError("demo manifest artifact path is invalid")
        if sha256(artifact_path.read_bytes()).hexdigest() != artifact["sha256"]:
            raise ValueError("demo manifest artifact digest mismatch")
        resolved[artifact["role"]] = artifact_path
    payload = json.loads(resolved["demo-data"].read_text(encoding="utf-8"))
    validate_demo_dataset(payload)
    if payload["datasetId"] != manifest.get("datasetId"):
        raise ValueError("demo dataset and manifest IDs differ")
    return DemoDataset(payload, manifest)


class DemoOperationalRepository:
    """Replace only the named synthetic demo dataset in PostgreSQL."""

    def __init__(self, connection: object) -> None:
        self.connection = connection

    def initialize(self, schema_path: Path) -> None:
        self.connection.execute(schema_path.read_text(encoding="utf-8"))
        self.connection.commit()

    def replace(self, dataset: DemoDataset, *, manifest_sha256: str) -> None:
        payload = dataset.payload
        dataset_id = dataset.dataset_id
        with self.connection.transaction():
            self.connection.execute(
                "DELETE FROM groot_demo.dataset WHERE dataset_id = %s",
                (dataset_id,),
            )
            self.connection.execute(
                """
                INSERT INTO groot_demo.dataset
                  (dataset_id, classification, logical_as_of, manifest_sha256)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    dataset_id,
                    payload["classification"],
                    payload["logicalAsOf"],
                    manifest_sha256,
                ),
            )
            for plan in payload["planVersions"]:
                self.connection.execute(
                    """
                    INSERT INTO groot_demo.plan_version
                      (dataset_id, plan_id, version_code, parent_plan_id,
                       status, assumptions)
                    VALUES (%s, %s, %s, %s, %s, %s::jsonb)
                    """,
                    (
                        dataset_id,
                        plan["planId"],
                        plan["version"],
                        plan["parentPlanId"],
                        plan["status"],
                        json.dumps(plan["assumptions"], ensure_ascii=False),
                    ),
                )

            for case in payload["planningCases"]:
                self.connection.execute(
                    """
                    INSERT INTO groot_demo.planning_case
                      (dataset_id, scenario_id, case_label, review_status,
                       reviewed_assessment_ref, plan_id, supplier_id, material_id,
                       product_id, plant_id, customer_id, period_id,
                       committed_quantity, available_material_quantity,
                       capacity_quantity, production_quantity, shipment_quantity,
                       gap_quantity, unit)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                            %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        dataset_id,
                        case["scenarioId"],
                        case["caseLabel"],
                        case["reviewStatus"],
                        case["reviewedAssessmentRef"],
                        case["planId"],
                        case["supplierId"],
                        case["materialId"],
                        case["productId"],
                        case["plantId"],
                        case["customerId"],
                        case["periodId"],
                        case["committedQuantity"],
                        case["availableMaterialQuantity"],
                        case["capacityQuantity"],
                        case["productionQuantity"],
                        case["shipmentQuantity"],
                        case["gapQuantity"],
                        case["unit"],
                    ),
                )
            for case in payload["engineeringCases"]:
                self.connection.execute(
                    """
                    INSERT INTO groot_demo.engineering_case
                      (dataset_id, change_id, target_design_id, material_id,
                       review_status, risk_classification, causal_conclusion,
                       decision_status, reviewed_assessment_ref)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        dataset_id,
                        case["changeId"],
                        case["targetDesignId"],
                        case["materialId"],
                        case["reviewStatus"],
                        case["riskClassification"],
                        case["causalConclusion"],
                        case["decisionStatus"],
                        case["reviewedAssessmentRef"],
                    ),
                )

    def delete(self, dataset_id: str) -> None:
        with self.connection.transaction():
            self.connection.execute(
                "DELETE FROM groot_demo.dataset WHERE dataset_id = %s",
                (dataset_id,),
            )
