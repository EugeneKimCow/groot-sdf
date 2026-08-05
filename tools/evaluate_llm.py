#!/usr/bin/env python3
"""Run locked local-model gates, optionally against a live TypeDB schema/fixture."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from uuid import uuid4

from typedb.driver import Credentials, DriverOptions, DriverTlsConfig, TransactionType, TypeDB

from groot.llm import LLMSettings, OpenAICompatibleLLMClient
from groot.llm_evaluation import QueryGateResult, StaticTypeQLGate, evaluate_model
from groot.query_safety import (
    FixtureApproval,
    ScopeApproval,
    TypeDBQuerySafetyValidator,
    query_sha256,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class LiveTypeDBQueryGate:
    def __init__(self) -> None:
        self.database = f"groot_llm_eval_{uuid4().hex}"
        self.driver = TypeDB.driver(
            os.environ.get("TYPEDB_ADDRESS", "localhost:1729"),
            Credentials(
                os.environ.get("TYPEDB_USERNAME", "admin"),
                os.environ.get("TYPEDB_PASSWORD", "password"),
            ),
            DriverOptions(DriverTlsConfig.disabled()),
        )
        self.driver.databases.create(self.database)
        transaction = self.driver.transaction(self.database, TransactionType.SCHEMA)
        try:
            for module in sorted((PROJECT_ROOT / "typedb/schema").glob("*.tql")):
                transaction.query(module.read_text(encoding="utf-8")).resolve()
            transaction.commit()
        finally:
            if transaction.is_open():
                transaction.close()

    def assess(self, query: str) -> QueryGateResult:
        digest = query_sha256(query)
        transaction = self.driver.transaction(self.database, TransactionType.READ)
        try:
            assessment = TypeDBQuerySafetyValidator.assess(
                transaction,
                query,
                ScopeApproval(digest, "llm-evaluation-scope", True),
                FixtureApproval(digest, "llm-evaluation-fixture", False),
            )
            fixture_checked = False
            reasons = [
                reason
                for reason in assessment.rejection_reasons
                if reason != "fixture-approval-missing-or-stale"
            ]
            if (
                assessment.gate.parsed
                and assessment.gate.schema_checked
                and assessment.gate.read_only
            ):
                answer = transaction.query(query).resolve()
                list(answer.as_concept_rows())
                fixture_checked = True
            return QueryGateResult(
                assessment.gate.parsed,
                assessment.gate.schema_checked,
                assessment.gate.read_only,
                fixture_checked,
                tuple(reasons),
            )
        finally:
            transaction.close()

    def close(self) -> None:
        try:
            if self.driver.databases.contains(self.database):
                self.driver.databases.get(self.database).delete()
        finally:
            self.driver.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cases",
        type=Path,
        default=PROJECT_ROOT / "llm/evaluations/v0.3.0-gates.json",
    )
    parser.add_argument(
        "--typedb",
        action="store_true",
        help="run parse, schema, read-only, and fixture gates against live TypeDB",
    )
    args = parser.parse_args()
    suite = json.loads(args.cases.read_text(encoding="utf-8"))
    client = OpenAICompatibleLLMClient(LLMSettings.from_env())
    gate = LiveTypeDBQueryGate() if args.typedb else StaticTypeQLGate()
    try:
        result = evaluate_model(client, suite, gate)
    finally:
        if isinstance(gate, LiveTypeDBQueryGate):
            gate.close()
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if result["summary"]["gateStatus"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
