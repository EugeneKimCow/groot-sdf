"""Trusted TypeDB writer for reviewed v0.3 RCA meaning and provenance."""

from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
import json
from typing import Any, Mapping

from typedb.driver import TransactionType

from groot.scenario import LockedScenario, validate_locked_scenario


def _literal(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _datetime_literal(value: str) -> str:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(UTC).replace(tzinfo=None)
    return parsed.isoformat(timespec="microseconds")


def _payload_sha256(value: Mapping[str, Any]) -> str:
    encoded = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


class SopTypeDBRepository:
    def __init__(self, driver: object, database: str) -> None:
        if not database.strip():
            raise ValueError("database is required")
        self.driver = driver
        self.database = database

    def ingest(
        self,
        package: LockedScenario,
        *,
        scenario_manifest_sha256: str,
        ledger_fingerprint: str,
    ) -> None:
        validate_locked_scenario(package.scenario, package.evaluation)
        query = self._insert_query(
            package,
            scenario_manifest_sha256=scenario_manifest_sha256,
            ledger_fingerprint=ledger_fingerprint,
        )
        transaction = self.driver.transaction(self.database, TransactionType.WRITE)
        try:
            answer = transaction.query(query).resolve()
            rows = list(answer.as_concept_rows())
            if len(rows) != 1:
                transaction.rollback()
                raise LookupError(
                    "v0.3 ingest requires the AAS-grounded canonical material"
                )
            transaction.commit()
        finally:
            if transaction.is_open():
                transaction.close()

    @staticmethod
    def _insert_query(
        package: LockedScenario,
        *,
        scenario_manifest_sha256: str,
        ledger_fingerprint: str,
    ) -> str:
        scenario = package.scenario
        evaluation = package.evaluation
        material_id = scenario["supply"]["materialId"]
        scope = scenario["affectedScope"]
        product_id = scope["products"][0]
        plant_id = scope["plants"][0]
        customer_id = scope["customers"][0]
        deviation_id = scenario["deviation"]["deviationId"]
        lines = [
            "match",
            f"  $material isa material, has rid {_literal(material_id)};",
            "insert",
            f"  $product isa product, has rid {_literal(product_id)},",
            '    has name "PCV-N78 12S synthetic module";',
            f"  $plant isa plant, has rid {_literal(plant_id)},",
            '    has name "Synthetic Ochang pilot plant";',
            f"  $customer isa customer, has rid {_literal(customer_id)},",
            '    has name "Synthetic Aurora CV customer";',
            f"  $deviation isa deviation, has rid {_literal(deviation_id)},",
            '    has status "reviewed",',
            f"    has source-ref {_literal('scenario:' + scenario['scenarioId'])};",
            "  deviation-scope(",
            "    scoped-deviation: $deviation, affected-product: $product,",
            "    affected-plant: $plant, affected-customer: $customer",
            f"  ) has period-code {_literal(scope['periods'][0])};",
        ]

        plan_variables: dict[str, str] = {}
        for index, plan in enumerate(scenario["plans"]):
            variable = f"plan{index}"
            plan_variables[plan["planId"]] = variable
            status = "active" if plan["activeUntil"] is None else "superseded"
            lines.extend(
                [
                    f"  ${variable} isa plan, has rid {_literal(plan['planId'])},",
                    f"    has name {_literal('Synthetic S&OP plan ' + str(plan['version']))},",
                    f"    has version-code {_literal(str(plan['version']))},",
                    f"    has status {_literal(status)},",
                    f"    has valid-from {_datetime_literal(plan['activeFrom'])};",
                    "  plan-scope(",
                    f"    scoped-plan: ${variable}, planned-product: $product,",
                    "    planned-plant: $plant, planned-customer: $customer",
                    "  );",
                ]
            )
        for plan in scenario["plans"]:
            if plan["parentPlanId"] is None:
                continue
            parent = plan_variables[plan["parentPlanId"]]
            child = plan_variables[plan["planId"]]
            lines.extend(
                [
                    "  plan-supersession(",
                    f"    superseded-plan: ${parent}, successor-plan: ${child}",
                    f"  ) has source-ref {_literal('scenario:' + scenario['scenarioId'])};",
                ]
            )

        evidence_variables: dict[str, str] = {}
        for index, evidence in enumerate(scenario["evidence"]):
            variable = f"evidence{index}"
            evidence_variables[evidence["evidenceId"]] = variable
            snapshot = evidence.get("sourceSha256", scenario_manifest_sha256)
            lines.extend(
                [
                    f"  ${variable} isa evidence,",
                    f"    has rid {_literal(evidence['evidenceId'])},",
                    f"    has evidence-kind {_literal(evidence['kind'])},",
                    f"    has source-ref {_literal(evidence['locator'])},",
                    f"    has snapshot-sha256 {_literal(snapshot)};",
                ]
            )

        counterfactual_variables: dict[str, str] = {}
        for index, test in enumerate(scenario["counterfactualTests"]):
            variable = f"counterfactual{index}"
            counterfactual_variables[test["testId"]] = variable
            status = "policy-valid" if test["policyValid"] else "policy-invalid"
            lines.extend(
                [
                    f"  ${variable} isa counterfactual-test,",
                    f"    has rid {_literal(test['testId'])},",
                    f"    has status {_literal(status)},",
                    f"    has source-ref {_literal('scenario:' + scenario['scenarioId'])},",
                    f"    has snapshot-sha256 {_literal(_payload_sha256(test))};",
                ]
            )

        hypothesis_variables: dict[str, str] = {}
        for index, claim in enumerate(evaluation["causalAssessments"]):
            variable = f"hypothesis{index}"
            hypothesis_variables[claim["claimId"]] = variable
            lines.extend(
                [
                    f"  ${variable} isa causal-hypothesis,",
                    f"    has rid {_literal(claim['claimId'])},",
                    f"    has claim-text {_literal(claim['statement'])},",
                    f"    has status {_literal(claim['verdict'])},",
                    f"    has classification {_literal(claim['classification'])};",
                ]
            )
            for evidence_id in claim["supportingEvidenceIds"]:
                lines.extend(
                    [
                        "  hypothesis-evidence(",
                        f"    evidenced-hypothesis: ${variable},",
                        f"    cited-evidence: ${evidence_variables[evidence_id]}",
                        '  ) has role-name "supporting";',
                    ]
                )
            for evidence_id in claim["refutingEvidenceIds"]:
                lines.extend(
                    [
                        "  hypothesis-evidence(",
                        f"    evidenced-hypothesis: ${variable},",
                        f"    cited-evidence: ${evidence_variables[evidence_id]}",
                        '  ) has role-name "refuting";',
                    ]
                )
            test_id = claim["counterfactualTestId"]
            if claim["verdict"] == "supported" and test_id is not None:
                lines.extend(
                    [
                        "  causal-assessment(",
                        "    assessed-deviation: $deviation,",
                        f"    assessed-hypothesis: ${variable},",
                        f"    tested-counterfactual: ${counterfactual_variables[test_id]}",
                        f"  ) has classification {_literal(claim['classification'])},",
                        f"    has status {_literal(claim['verdict'])},",
                        f"    has source-ref {_literal('ledger:' + ledger_fingerprint)};",
                    ]
                )

        final = evaluation["finalAssessment"]
        decision_time = _datetime_literal(scenario["asOf"])
        lines.extend(
            [
                "  $decision isa decision,",
                '    has rid "DEC-SOP-2026-W29-001",',
                f"    has status {_literal(final['decisionStatus'])},",
                f"    has decided-at {decision_time};",
            ]
        )
        cited_ids = sorted(
            {
                evidence_id
                for claim in evaluation["causalAssessments"]
                for evidence_id in (
                    claim["supportingEvidenceIds"] + claim["refutingEvidenceIds"]
                )
            }
        )
        for evidence_id in cited_ids:
            lines.extend(
                [
                    "  decision-evidence(",
                    f"    evidenced-decision: $decision, supporting-evidence: ${evidence_variables[evidence_id]}",
                    "  );",
                ]
            )
        return "\n".join(lines)
