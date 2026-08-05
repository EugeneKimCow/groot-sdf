"""Trusted TypeDB writer for reviewed v0.4 R&D change-risk meaning."""

from __future__ import annotations

from datetime import UTC, datetime
import hashlib
import json
from typing import Any

from typedb.driver import TransactionType

from groot.rd import LockedRdScenario, derive_change_risk_answer, validate_rd_scenario


def _literal(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _datetime_literal(value: str) -> str:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(UTC).replace(tzinfo=None)
    return parsed.isoformat(timespec="microseconds")


class RdTypeDBRepository:
    """Persist the reviewed CQ-11 result, never a model-generated conclusion."""

    def __init__(self, driver: object, database: str) -> None:
        if not database.strip():
            raise ValueError("database is required")
        self.driver = driver
        self.database = database

    def ingest(self, package: LockedRdScenario) -> None:
        validate_rd_scenario(package)
        transaction = self.driver.transaction(self.database, TransactionType.WRITE)
        try:
            answer = transaction.query(self._insert_query(package)).resolve()
            list(answer.as_concept_rows())
            transaction.commit()
        finally:
            if transaction.is_open():
                transaction.close()

    @staticmethod
    def _insert_query(package: LockedRdScenario) -> str:
        scenario = package.scenario
        evaluation = package.evaluation
        answer = derive_change_risk_answer(package)
        proposal = scenario["changeProposal"]
        historical = scenario["historicalCase"]
        legacy_manifest = json.loads(
            (package.legacy_root / "manifest.json").read_text(encoding="utf-8")
        )
        source_digests = {
            source["path"]: source["sha256"] for source in legacy_manifest["sources"]
        }
        external_rid = "EXT-RD-" + hashlib.sha256(
            proposal["itemCode"].encode("utf-8")
        ).hexdigest()[:20]
        lines = [
            "insert",
            "  $material isa material,",
            f"    has rid {_literal(proposal['materialId'])},",
            f"    has name {_literal(proposal['supplierGrade'])};",
            "  $external isa external-record,",
            f"    has rid {_literal(external_rid)},",
            '    has source-system "erp",',
            f"    has external-id {_literal(proposal['itemCode'])},",
            f"    has source-ref {_literal('lab0-semantic-fabric/data/mds/item_master.csv')};",
            "  external-identity(canonical: $material, external: $external)",
            '    has mapping-version "legacy-v0.4",',
            f"    has source-ref {_literal('lab0-semantic-fabric/data/mds/item_master.csv')};",
            "  $change isa engineering-change,",
            f"    has rid {_literal(proposal['planId'])},",
            '    has status "proposed",',
            f"    has source-ref {_literal('scenario:' + scenario['scenarioId'])};",
            "  change-material(proposed-change: $change, proposed-material: $material)",
            f"    has role-name {_literal(proposal['role'])},",
            f"    has source-ref {_literal('scenario:' + scenario['scenarioId'])};",
            "  $target isa engineering-design,",
            f"    has rid {_literal(proposal['targetDesignId'])},",
            f"    has version-code {_literal(proposal['targetRevision'])},",
            '    has status "target",',
            f"    has source-ref {_literal('scenario:' + scenario['scenarioId'])};",
            "  $historical isa engineering-design,",
            f"    has rid {_literal(historical['designId'])},",
            f"    has version-code {_literal(historical['revision'])},",
            '    has status "historical",',
            f"    has source-ref {_literal('scenario:' + scenario['scenarioId'])};",
            "  change-design-context(",
            "    contextual-change: $change, target-design: $target,",
            "    historical-design: $historical",
            f"  ) has status {_literal(answer['transferStatus'])},",
            f"    has source-ref {_literal('scenario:' + scenario['scenarioId'])};",
        ]

        condition_variables: list[str] = []
        for index, condition in enumerate(answer["matchedConditions"]):
            variable = f"condition{index}"
            condition_variables.append(variable)
            lines.extend(
                [
                    f"  ${variable} isa historical-condition,",
                    f"    has rid {_literal(condition)},",
                    '    has status "reviewed-match",',
                    f"    has classification {_literal(answer['riskClassification'])},",
                    f"    has source-ref {_literal('scenario:' + scenario['scenarioId'])};",
                    f"  change-risk(assessed-change: $change, matched-condition: ${variable})",
                    f"    has classification {_literal(answer['riskClassification'])},",
                    f"    has status {_literal(answer['transferStatus'])},",
                    "    has causal-conclusion false,",
                    f"    has source-ref {_literal('gold:' + evaluation['scenarioId'])};",
                ]
            )

        evidence_variables: list[str] = []
        for index, evidence in enumerate(scenario["evidence"]):
            variable = f"evidence{index}"
            evidence_variables.append(variable)
            digest = source_digests[evidence["locator"]]
            lines.extend(
                [
                    f"  ${variable} isa evidence,",
                    f"    has rid {_literal(evidence['evidenceId'])},",
                    f"    has evidence-kind {_literal(evidence['kind'])},",
                    f"    has source-ref {_literal(evidence['locator'] + '#' + evidence['recordKey'])},",
                    f"    has snapshot-sha256 {_literal(digest)};",
                    f"  change-evidence(evidenced-change: $change, risk-evidence: ${variable})",
                    '    has role-name "supporting";',
                ]
            )

        decision = evaluation["decision"]
        lines.extend(
            [
                "  $decision isa decision,",
                f"    has rid {_literal(decision['decisionId'])},",
                f"    has status {_literal(decision['status'])},",
                f"    has decided-at {_datetime_literal(scenario['logicalAsOf'])};",
                "  change-decision(governed-change: $change, risk-decision: $decision)",
                f"    has source-ref {_literal('gold:' + evaluation['scenarioId'])};",
            ]
        )
        for variable in evidence_variables:
            lines.extend(
                [
                    "  decision-evidence(",
                    f"    evidenced-decision: $decision, supporting-evidence: ${variable}",
                    "  );",
                ]
            )
        return "\n".join(lines)
