"""PostgreSQL-owned operational rows for the locked S&OP scenario."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Any, Mapping

from groot.scenario import LockedScenario, calculate_outcome, validate_locked_scenario


_SHA256 = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class OperationalSnapshot:
    payload: Mapping[str, Any]
    fingerprint: str

    def canonical_json(self) -> str:
        return json.dumps(
            self.payload,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ) + "\n"


def build_operational_snapshot(
    package: LockedScenario,
    *,
    manifest_sha256: str,
) -> OperationalSnapshot:
    if not _SHA256.fullmatch(manifest_sha256):
        raise ValueError("manifest_sha256 must be a lowercase SHA-256")
    validate_locked_scenario(package.scenario, package.evaluation)
    scenario = package.scenario
    deviation = scenario["deviation"]
    supply = scenario["supply"]
    operations = scenario["operations"]
    scope = scenario["affectedScope"]
    active_plan = next(
        plan
        for plan in scenario["plans"]
        if plan["customerCommitmentRecordedAt"] is not None
    )
    outcome = calculate_outcome(scenario)
    payload = {
        "scenario": {
            "scenarioId": scenario["scenarioId"],
            "classification": scenario["classification"],
            "logicalAsOf": scenario["asOf"],
            "manifestSha256": manifest_sha256,
        },
        "commitment": {
            "deviationId": deviation["deviationId"],
            "planId": active_plan["planId"],
            "customerId": scope["customers"][0],
            "productId": scope["products"][0],
            "periodId": scope["periods"][0],
            "dueDate": deviation["dueDate"],
            "committedQuantity": deviation["committedQuantity"],
            "unit": deviation["unit"],
        },
        "supply": {
            "materialId": supply["materialId"],
            "supplierId": supply["supplierId"],
            "plannedReceiptDate": supply["plannedReceiptDate"],
            "delayedReceiptDate": supply["delayedReceiptDate"],
            "productionCutoffDate": supply["productionCutoffDate"],
            "initialInventoryQuantity": supply["initialInventoryQuantity"],
            "plannedReceiptQuantity": supply["plannedReceiptQuantity"],
            "availableByCutoffQuantity": supply[
                "availableByProductionCutoffQuantity"
            ],
            "delayedQuantity": supply["delayedQuantity"],
            "unit": supply["unit"],
        },
        "production": {
            "plantId": operations["plantId"],
            "capacityQuantity": operations["capacityQuantity"],
            "materialUsagePerUnit": operations["materialUsagePerFinishedUnit"],
            "productionQuantity": outcome.production_quantity,
            "shipmentQuantity": outcome.shipment_quantity,
            "gapQuantity": outcome.gap_quantity,
        },
    }
    canonical = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return OperationalSnapshot(payload, sha256(canonical.encode("utf-8")).hexdigest())


class PostgresOperationalRepository:
    """Replace only the named synthetic scenario in PostgreSQL-owned tables."""

    def __init__(self, connection: object) -> None:
        self.connection = connection

    def initialize(self, schema_path: Path) -> None:
        self.connection.execute(schema_path.read_text(encoding="utf-8"))
        self.connection.commit()

    def replace(self, snapshot: OperationalSnapshot) -> None:
        payload = snapshot.payload
        scenario = payload["scenario"]
        commitment = payload["commitment"]
        supply = payload["supply"]
        production = payload["production"]
        scenario_id = scenario["scenarioId"]
        with self.connection.transaction():
            self.connection.execute(
                "DELETE FROM groot_ops.scenario_snapshot WHERE scenario_id = %s",
                (scenario_id,),
            )
            self.connection.execute(
                """
                INSERT INTO groot_ops.scenario_snapshot
                  (scenario_id, classification, logical_as_of, manifest_sha256,
                   snapshot_fingerprint)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    scenario_id,
                    scenario["classification"],
                    scenario["logicalAsOf"],
                    scenario["manifestSha256"],
                    snapshot.fingerprint,
                ),
            )
            self.connection.execute(
                """
                INSERT INTO groot_ops.customer_commitment
                  (scenario_id, deviation_id, plan_id, customer_id, product_id,
                   period_id, due_date, committed_quantity, unit)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    scenario_id,
                    commitment["deviationId"],
                    commitment["planId"],
                    commitment["customerId"],
                    commitment["productId"],
                    commitment["periodId"],
                    commitment["dueDate"],
                    commitment["committedQuantity"],
                    commitment["unit"],
                ),
            )
            self.connection.execute(
                """
                INSERT INTO groot_ops.material_supply
                  (scenario_id, material_id, supplier_id, planned_receipt_date,
                   delayed_receipt_date, production_cutoff_date,
                   initial_inventory_quantity, planned_receipt_quantity,
                   available_by_cutoff_quantity, delayed_quantity, unit)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    scenario_id,
                    supply["materialId"],
                    supply["supplierId"],
                    supply["plannedReceiptDate"],
                    supply["delayedReceiptDate"],
                    supply["productionCutoffDate"],
                    supply["initialInventoryQuantity"],
                    supply["plannedReceiptQuantity"],
                    supply["availableByCutoffQuantity"],
                    supply["delayedQuantity"],
                    supply["unit"],
                ),
            )
            self.connection.execute(
                """
                INSERT INTO groot_ops.production_outcome
                  (scenario_id, plant_id, capacity_quantity,
                   material_usage_per_unit, production_quantity,
                   shipment_quantity, gap_quantity)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    scenario_id,
                    production["plantId"],
                    production["capacityQuantity"],
                    production["materialUsagePerUnit"],
                    int(production["productionQuantity"]),
                    int(production["shipmentQuantity"]),
                    int(production["gapQuantity"]),
                ),
            )

    def stored_fingerprint(self, scenario_id: str) -> str | None:
        row = self.connection.execute(
            """
            SELECT snapshot_fingerprint
            FROM groot_ops.scenario_snapshot
            WHERE scenario_id = %s
            """,
            (scenario_id,),
        ).fetchone()
        return None if row is None else str(row[0])

    def delete(self, scenario_id: str) -> None:
        with self.connection.transaction():
            self.connection.execute(
                "DELETE FROM groot_ops.scenario_snapshot WHERE scenario_id = %s",
                (scenario_id,),
            )
