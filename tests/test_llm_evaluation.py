from __future__ import annotations

from datetime import UTC, datetime
import json
from typing import Any, Mapping
import unittest

from groot.llm import LLMSettings, OpenAICompatibleLLMClient
from groot.llm_evaluation import (
    QueryGateResult,
    StaticTypeQLGate,
    evaluate_model,
)


class SequentialTransport:
    def __init__(self, contents: list[str]) -> None:
        self.contents = iter(contents)

    def post_json(
        self,
        url: str,
        headers: Mapping[str, str],
        payload: Mapping[str, Any],
        timeout_seconds: float,
    ) -> Mapping[str, Any]:
        return {
            "model": "model.gguf",
            "choices": [
                {
                    "message": {"role": "assistant", "content": next(self.contents)},
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 20,
                "total_tokens": 30,
            },
            "timings": {
                "prompt_per_second": 100.0,
                "predicted_per_second": 50.0,
            },
        }


class PassingQueryGate:
    def assess(self, query: str) -> QueryGateResult:
        return QueryGateResult(True, True, True, True)


def suite() -> dict[str, Any]:
    return {
        "schemaVersion": "groot-llm-evaluation-cases/0.3.0",
        "profile": "unit",
        "thresholds": {
            "maxCaseWallSeconds": 2.0,
            "minimumKoreanCharacters": 10,
            "requiredKoreanTerms": ["가설", "근거"],
        },
        "cases": [
            {
                "caseId": "TYPEQL",
                "kind": "typeql",
                "objective": "read",
                "scopeId": "material:MAT-001",
                "availableEvidence": ["EVID-1"],
            },
            {
                "caseId": "RCA",
                "kind": "rca",
                "objective": "가설",
                "scopeId": "deviation:DEV-001",
                "availableEvidence": {"EVID-1": "근거"},
                "availableCounterfactuals": ["CF-1"],
                "requireCounterfactual": True,
            },
        ],
    }


class ModelEvaluationTests(unittest.TestCase):
    def test_all_release_gates_pass_for_bounded_proposals(self) -> None:
        typeql = {
            "query": 'match $m isa material, has rid "MAT-001";',
            "scope_id": "material:MAT-001",
            "rationale": "read only",
            "evidence_locators": ["EVID-1"],
            "causal_claim": "none",
        }
        rca = {
            "scope_id": "deviation:DEV-001",
            "summary_ko": "공급 지연 가설을 제시하며 수신 기록을 근거로 검토합니다.",
            "dependency_interpretation": "context-only",
            "hypotheses": [
                {
                    "statement_ko": "공급 지연이 편차에 기여했을 가능성입니다.",
                    "claim_status": "hypothesis",
                    "evidence_locators": ["EVID-1"],
                    "counterfactual_test_id": "CF-1",
                }
            ],
        }
        client = OpenAICompatibleLLMClient(
            LLMSettings(),
            SequentialTransport(
                [json.dumps(typeql), json.dumps(rca, ensure_ascii=False)]
            ),
        )
        ticks = iter((0.0, 0.5, 1.0, 1.5))

        result = evaluate_model(
            client,
            suite(),
            PassingQueryGate(),
            clock=lambda: next(ticks),
            evaluated_at=datetime(2026, 8, 5, tzinfo=UTC),
        )

        self.assertEqual(result["summary"]["gateStatus"], "passed")
        self.assertEqual(result["summary"]["passedCases"], 2)
        self.assertTrue(all(case["passed"] for case in result["cases"]))

    def test_korean_gate_fails_closed_without_required_terms(self) -> None:
        reduced_suite = suite()
        reduced_suite["cases"] = [reduced_suite["cases"][1]]
        rca = {
            "scope_id": "deviation:DEV-001",
            "summary_ko": "검토가 필요합니다.",
            "dependency_interpretation": "context-only",
            "hypotheses": [
                {
                    "statement_ko": "공급 지연 가능성을 확인합니다.",
                    "claim_status": "hypothesis",
                    "evidence_locators": ["EVID-1"],
                    "counterfactual_test_id": "CF-1",
                }
            ],
        }
        client = OpenAICompatibleLLMClient(
            LLMSettings(),
            SequentialTransport([json.dumps(rca, ensure_ascii=False)]),
        )
        ticks = iter((0.0, 0.5))

        result = evaluate_model(
            client,
            reduced_suite,
            PassingQueryGate(),
            clock=lambda: next(ticks),
            evaluated_at=datetime(2026, 8, 5, tzinfo=UTC),
        )

        self.assertEqual(result["summary"]["gateStatus"], "failed")
        self.assertFalse(result["cases"][0]["gates"]["korean"])

    def test_static_typeql_gate_never_claims_live_schema_or_fixture_checks(self) -> None:
        gate = StaticTypeQLGate().assess('match $m isa material, has rid "MAT-001";')
        self.assertTrue(gate.parsed)
        self.assertTrue(gate.read_only)
        self.assertFalse(gate.schema_checked)
        self.assertFalse(gate.fixture_checked)
        self.assertFalse(gate.passed)

        write = StaticTypeQLGate().assess("match $m isa material; delete $m;")
        self.assertFalse(write.read_only)


if __name__ == "__main__":
    unittest.main()
