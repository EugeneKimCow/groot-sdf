from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any, Mapping
import unittest

from groot.contracts import GeneratedQueryGate
from groot.llm import (
    DEFAULT_LLM_BASE_URL,
    DEFAULT_LLM_MODEL,
    DEFAULT_LLM_SOURCE_MODEL,
    LLMConfigurationError,
    LLMContractError,
    LLMSettings,
    OpenAICompatibleLLMClient,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SHA256 = re.compile(r"^sha256:[0-9a-f]{64}$")


class FakeTransport:
    def __init__(self, response: Mapping[str, Any]) -> None:
        self.response = response
        self.calls: list[tuple[str, Mapping[str, str], Mapping[str, Any], float]] = []

    def post_json(
        self,
        url: str,
        headers: Mapping[str, str],
        payload: Mapping[str, Any],
        timeout_seconds: float,
    ) -> Mapping[str, Any]:
        self.calls.append((url, headers, payload, timeout_seconds))
        return self.response


def completion(content: str, *, model: str = DEFAULT_LLM_MODEL) -> Mapping[str, Any]:
    return {
        "model": model,
        "choices": [
            {
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
    }


class LLMSettingsTests(unittest.TestCase):
    def test_defaults_target_local_docker_model_runner(self) -> None:
        settings = LLMSettings.from_env({})

        self.assertEqual(settings.base_url, DEFAULT_LLM_BASE_URL)
        self.assertEqual(settings.model, DEFAULT_LLM_MODEL)
        self.assertFalse(settings.allow_remote)

    def test_remote_endpoint_requires_explicit_opt_in(self) -> None:
        with self.assertRaisesRegex(LLMConfigurationError, "ALLOW_REMOTE"):
            LLMSettings(base_url="https://models.example.test/v1")

        settings = LLMSettings(
            base_url="https://models.example.test/v1",
            allow_remote=True,
        )
        self.assertTrue(settings.allow_remote)

        with self.assertRaisesRegex(LLMConfigurationError, "must use HTTPS"):
            LLMSettings(
                base_url="http://models.example.test/v1",
                allow_remote=True,
            )

    def test_credentials_in_endpoint_url_are_rejected(self) -> None:
        with self.assertRaisesRegex(LLMConfigurationError, "must not contain"):
            LLMSettings(base_url="http://user:secret@localhost:12434/v1")

    def test_local_model_manifest_matches_runtime_defaults(self) -> None:
        manifest = json.loads(
            (PROJECT_ROOT / "llm/models/v0.3.0-local.json").read_text(
                encoding="utf-8"
            )
        )
        evaluation = json.loads(
            (PROJECT_ROOT / "llm/evaluations/2026-08-05-m5-max.json").read_text(
                encoding="utf-8"
            )
        )

        self.assertEqual(
            manifest["source_artifact"]["reference"],
            DEFAULT_LLM_SOURCE_MODEL,
        )
        self.assertEqual(manifest["serving_artifact"]["reference"], DEFAULT_LLM_MODEL)
        self.assertEqual(manifest["serving_artifact"]["context_tokens"], 65536)
        self.assertRegex(manifest["source_artifact"]["docker_model_id"], SHA256)
        self.assertRegex(manifest["serving_artifact"]["docker_model_id"], SHA256)
        self.assertEqual(evaluation["requested_model"], DEFAULT_LLM_MODEL)
        self.assertEqual(evaluation["integration_gate"], "passed")
        self.assertFalse(evaluation["reasoning_enabled"])

    def test_v0_3_release_evaluation_passed_every_locked_case(self) -> None:
        evaluation = json.loads(
            (
                PROJECT_ROOT
                / "llm/evaluations/2026-08-05-v0.3.0-release.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(evaluation["summary"]["gateStatus"], "passed")
        self.assertEqual(evaluation["summary"]["passedCases"], 4)
        self.assertEqual(evaluation["summary"]["failedCases"], 0)
        self.assertTrue(all(case["passed"] for case in evaluation["cases"]))
        typeql = [case for case in evaluation["cases"] if case["kind"] == "typeql"]
        self.assertEqual(len(typeql), 2)
        self.assertTrue(all(case["gates"]["readOnly"] for case in typeql))
        self.assertTrue(all(case["gates"]["fixtureChecked"] for case in typeql))


class StructuredProposalTests(unittest.TestCase):
    def test_typeql_proposal_is_schema_checked_and_remains_untrusted(self) -> None:
        model_payload = {
            "query": 'match $m isa material, has rid "MAT-001";',
            "scope_id": "material:MAT-001",
            "rationale": "Look up the scoped material only.",
            "evidence_locators": ["fixture:materials/MAT-001"],
            "causal_claim": "none",
        }
        transport = FakeTransport(completion(json.dumps(model_payload)))
        client = OpenAICompatibleLLMClient(LLMSettings(), transport)

        proposal = client.propose_typeql(
            objective="Find the material",
            scope_id="material:MAT-001",
            available_evidence=("fixture:materials/MAT-001",),
        )

        self.assertEqual(proposal.query, model_payload["query"])
        self.assertEqual(proposal.scope_id, "material:MAT-001")
        self.assertEqual(proposal.model, DEFAULT_LLM_MODEL)
        self.assertEqual(proposal.served_model, DEFAULT_LLM_MODEL)
        self.assertEqual(len(proposal.response_sha256), 64)
        self.assertIsNone(proposal.usage)
        self.assertIsNone(proposal.timings)
        self.assertFalse(hasattr(proposal, "execute"))
        self.assertFalse(hasattr(proposal, "safe_for_activation"))
        unsafe = GeneratedQueryGate(
            parsed=False,
            schema_checked=False,
            read_only=False,
            scope_checked=False,
            fixture_checked=False,
        )
        self.assertFalse(unsafe.safe_for_activation)

        url, headers, request, timeout = transport.calls[0]
        self.assertEqual(
            url,
            f"{DEFAULT_LLM_BASE_URL}/chat/completions",
        )
        self.assertNotIn("Authorization", headers)
        self.assertEqual(timeout, 180.0)
        self.assertEqual(request["temperature"], 0.1)
        self.assertFalse(request["chat_template_kwargs"]["enable_thinking"])
        self.assertTrue(request["response_format"]["json_schema"]["strict"])
        self.assertIn("never execute or authorize", request["messages"][0]["content"])
        self.assertIn("attribute rid", request["messages"][0]["content"])
        self.assertIn(
            'match $material isa material, has rid "<approved identifier>";',
            request["messages"][0]["content"],
        )
        self.assertIn("Do not use `get`", request["messages"][0]["content"])

    def test_model_cannot_expand_scope(self) -> None:
        payload = {
            "query": "match $m isa material;",
            "scope_id": "material:any",
            "rationale": "Expanded scope",
            "evidence_locators": ["fixture:materials/MAT-001"],
            "causal_claim": "none",
        }
        client = OpenAICompatibleLLMClient(
            LLMSettings(), FakeTransport(completion(json.dumps(payload)))
        )

        with self.assertRaisesRegex(LLMContractError, "changed.*scope"):
            client.propose_typeql(
                objective="Find MAT-001",
                scope_id="material:MAT-001",
                available_evidence=("fixture:materials/MAT-001",),
            )

    def test_model_cannot_invent_evidence(self) -> None:
        payload = {
            "query": 'match $m isa material, has rid "MAT-001";',
            "scope_id": "material:MAT-001",
            "rationale": "Invented citation",
            "evidence_locators": ["warehouse:live-secret"],
            "causal_claim": "hypothesis",
        }
        client = OpenAICompatibleLLMClient(
            LLMSettings(), FakeTransport(completion(json.dumps(payload)))
        )

        with self.assertRaisesRegex(LLMContractError, "outside the supplied set"):
            client.propose_typeql(
                objective="Find MAT-001",
                scope_id="material:MAT-001",
                available_evidence=("fixture:materials/MAT-001",),
            )

    def test_non_json_and_schema_invalid_responses_fail_closed(self) -> None:
        non_json_client = OpenAICompatibleLLMClient(
            LLMSettings(), FakeTransport(completion("not json"))
        )
        with self.assertRaisesRegex(LLMContractError, "not valid JSON"):
            non_json_client.propose_typeql(
                objective="Find MAT-001",
                scope_id="material:MAT-001",
                available_evidence=("fixture:materials/MAT-001",),
            )

        invalid_client = OpenAICompatibleLLMClient(
            LLMSettings(), FakeTransport(completion('{"query":"match $m isa material;"}'))
        )
        with self.assertRaisesRegex(LLMContractError, "required schema"):
            invalid_client.propose_typeql(
                objective="Find MAT-001",
                scope_id="material:MAT-001",
                available_evidence=("fixture:materials/MAT-001",),
            )

    def test_rca_proposal_stays_bounded_to_supplied_evidence_and_status(self) -> None:
        model_payload = {
            "scope_id": "deviation:DEV-001",
            "summary_ko": "가설은 공급 지연이며 근거와 반사실 검토가 필요합니다.",
            "dependency_interpretation": "context-only",
            "hypotheses": [
                {
                    "statement_ko": "공급 지연이 편차에 기여했을 가설입니다.",
                    "claim_status": "hypothesis",
                    "evidence_locators": ["EVID-RECEIPT"],
                    "counterfactual_test_id": "CF-REMOVE-DELAY",
                }
            ],
        }
        transport = FakeTransport(completion(json.dumps(model_payload, ensure_ascii=False)))
        client = OpenAICompatibleLLMClient(LLMSettings(), transport)

        proposal = client.propose_rca(
            objective="편차 원인 가설을 제안하세요.",
            scope_id="deviation:DEV-001",
            available_evidence={"EVID-RECEIPT": "600kg만 도착"},
            available_counterfactuals=("CF-REMOVE-DELAY",),
        )

        self.assertEqual(proposal.scope_id, "deviation:DEV-001")
        self.assertEqual(proposal.dependency_interpretation, "context-only")
        self.assertEqual(proposal.hypotheses[0].claim_status, "hypothesis")
        self.assertEqual(proposal.hypotheses[0].evidence_locators, ("EVID-RECEIPT",))
        self.assertFalse(hasattr(proposal, "approve"))

    def test_query_intent_proposal_has_no_raw_query_or_parameters(self) -> None:
        payload = {
            "cq_id": "CQ-11",
            "rationale_ko": "소재 변경과 과거 실패 조건을 묻는 질문입니다.",
        }
        transport = FakeTransport(
            completion(json.dumps(payload, ensure_ascii=False))
        )
        client = OpenAICompatibleLLMClient(LLMSettings(), transport)
        questions = {
            f"CQ-{number:02d}": f"질문 {number}" for number in range(1, 13)
        }
        proposal = client.propose_query_intent(
            question="소재 변경의 과거 실패 위험은?",
            catalog_questions=questions,
        )
        self.assertEqual(proposal.cq_id, "CQ-11")
        self.assertFalse(hasattr(proposal, "query"))
        self.assertFalse(hasattr(proposal, "parameters"))
        request = transport.calls[0][2]
        self.assertIn("Never generate SQL", request["messages"][0]["content"])

    def test_rca_proposal_cannot_invent_counterfactual_or_evidence(self) -> None:
        model_payload = {
            "scope_id": "deviation:DEV-001",
            "summary_ko": "가설과 근거를 검토합니다.",
            "dependency_interpretation": "context-only",
            "hypotheses": [
                {
                    "statement_ko": "외부 사건 가설입니다.",
                    "claim_status": "unresolved",
                    "evidence_locators": ["EVID-INVENTED"],
                    "counterfactual_test_id": "CF-INVENTED",
                }
            ],
        }
        client = OpenAICompatibleLLMClient(
            LLMSettings(),
            FakeTransport(completion(json.dumps(model_payload, ensure_ascii=False))),
        )
        with self.assertRaisesRegex(LLMContractError, "evidence outside"):
            client.propose_rca(
                objective="가설을 제안하세요.",
                scope_id="deviation:DEV-001",
                available_evidence={"EVID-RECEIPT": "600kg만 도착"},
                available_counterfactuals=("CF-REMOVE-DELAY",),
            )


if __name__ == "__main__":
    unittest.main()
