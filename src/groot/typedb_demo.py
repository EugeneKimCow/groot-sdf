"""Trusted TypeDB projection for unreviewed v0.5 demo scope and lineage."""

from __future__ import annotations

import json

from typedb.driver import TransactionType

from groot.demo import DemoDataset, validate_demo_dataset


def _literal(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


class DemoTypeDBRepository:
    """Store demo identity/scope/lineage without inventing causal assessments."""

    def __init__(self, driver: object, database: str) -> None:
        if not database.strip():
            raise ValueError("database is required")
        self.driver = driver
        self.database = database

    def ingest(self, dataset: DemoDataset, *, manifest_sha256: str) -> None:
        validate_demo_dataset(dataset.payload)
        query = self._insert_query(dataset, manifest_sha256=manifest_sha256)
        transaction = self.driver.transaction(self.database, TransactionType.WRITE)
        try:
            answer = transaction.query(query).resolve()
            rows = list(answer.as_concept_rows())
            if len(rows) != 1:
                transaction.rollback()
                raise LookupError("demo projection requires the AAS-grounded material")
            transaction.commit()
        finally:
            if transaction.is_open():
                transaction.close()

    @staticmethod
    def _insert_query(dataset: DemoDataset, *, manifest_sha256: str) -> str:
        payload = dataset.payload
        plans = {
            plan["planId"]: plan
            for plan in payload["planVersions"]
            if plan["planId"].startswith("DEMO-")
        }
        cases = [
            case
            for case in payload["planningCases"]
            if case["scenarioId"].startswith("SOP-DEMO-")
            and case["gapQuantity"] > 0
        ]
        if any(case["reviewStatus"] != "unreviewed" for case in cases):
            raise ValueError("demo TypeDB projection accepts only unreviewed cases")
        source_ref = f"demo:{dataset.dataset_id}:{manifest_sha256}"
        lines = [
            "match",
            '  $grounded_material isa material, has rid "MAT-NCM811-G2";',
            "insert",
            "  $material isa material,",
            '    has rid "MAT-NCM811-G3",',
            '    has name "NCM811-G3";',
            "  $external isa external-record,",
            '    has rid "EXT-DEMO-MAT-NCM811-G3",',
            '    has source-system "demo",',
            '    has external-id "MAT-NCM811-G3",',
            f"    has source-ref {_literal(source_ref)};",
            "  external-identity(canonical: $material, external: $external)",
            '    has mapping-version "groot-demo-mapping/0.5.0",',
            f"    has source-ref {_literal(source_ref)};",
            "  $product isa product,",
            '    has rid "FG-ESS-N78-08S",',
            '    has name "Synthetic ESS-N78 8S module";',
            "  $plant isa plant,",
            '    has rid "PLANT-GUMI-MODULE",',
            '    has name "Synthetic Gumi module plant";',
            "  $customer isa customer,",
            '    has rid "CUSTOMER-NOVA-ESS",',
            '    has name "Synthetic Nova ESS customer";',
        ]
        plan_variables: dict[str, str] = {}
        for index, plan in enumerate(plans.values()):
            variable = f"plan{index}"
            plan_variables[plan["planId"]] = variable
            lines.extend(
                [
                    f"  ${variable} isa plan,",
                    f"    has rid {_literal(plan['planId'])},",
                    f"    has name {_literal('Synthetic demo plan ' + plan['planId'])},",
                    f"    has version-code {_literal(plan['version'])},",
                    f"    has status {_literal(plan['status'])},",
                    "    has valid-from 2026-08-05T09:00:00;",
                    "  plan-scope(",
                    f"    scoped-plan: ${variable}, planned-product: $product,",
                    "    planned-plant: $plant, planned-customer: $customer",
                    "  );",
                ]
            )
        for plan in plans.values():
            parent = plan["parentPlanId"]
            if parent is None:
                continue
            lines.extend(
                [
                    "  plan-supersession(",
                    f"    superseded-plan: ${plan_variables[parent]},",
                    f"    successor-plan: ${plan_variables[plan['planId']]}",
                    f"  ) has source-ref {_literal(source_ref)};",
                ]
            )
        for index, case in enumerate(cases):
            variable = f"deviation{index}"
            lines.extend(
                [
                    f"  ${variable} isa deviation,",
                    f"    has rid {_literal('DEV-' + case['scenarioId'])},",
                    '    has status "unreviewed",',
                    f"    has source-ref {_literal(source_ref)};",
                    "  deviation-scope(",
                    f"    scoped-deviation: ${variable}, affected-product: $product,",
                    "    affected-plant: $plant, affected-customer: $customer",
                    f"  ) has period-code {_literal(case['periodId'])};",
                ]
            )
        lines.extend(
            [
                "  $change isa engineering-change,",
                '    has rid "PLN-DEMO-2026-015",',
                '    has status "unreviewed",',
                f"    has source-ref {_literal(source_ref)};",
                "  change-material(proposed-change: $change, proposed-material: $material)",
                '    has role-name "cathode-active-material",',
                f"    has source-ref {_literal(source_ref)};",
            ]
        )
        return "\n".join(lines)
