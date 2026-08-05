"""Release-quality model evaluation for the bounded GROOT proposal profiles."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
import re
import time
from typing import Any, Callable, Mapping, Protocol

from groot.llm import OpenAICompatibleLLMClient


EVALUATION_CASE_SCHEMA_VERSION = "groot-llm-evaluation-cases/0.3.0"
_HANGUL = re.compile(r"[가-힣]")
_MATCH_STAGE = re.compile(r"\bmatch\b", re.IGNORECASE)
_MUTATING_STAGE = re.compile(
    r"\b(insert|put|update|delete|define|undefine|redefine)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class QueryGateResult:
    parsed: bool
    schema_checked: bool
    read_only: bool
    fixture_checked: bool
    reasons: tuple[str, ...] = ()

    @property
    def passed(self) -> bool:
        return all(
            (self.parsed, self.schema_checked, self.read_only, self.fixture_checked)
        )


class QueryGate(Protocol):
    def assess(self, query: str) -> QueryGateResult: ...


class StaticTypeQLGate:
    """Fail-closed precheck; it never claims a server schema or fixture check."""

    def assess(self, query: str) -> QueryGateResult:
        parsed = bool(_MATCH_STAGE.search(query))
        read_only = not bool(_MUTATING_STAGE.search(query))
        reasons: list[str] = ["live-schema-and-fixture-gate-required"]
        if not parsed:
            reasons.append("match-stage-missing")
        if not read_only:
            reasons.append("query-is-not-read-only")
        return QueryGateResult(parsed, False, read_only, False, tuple(reasons))


def _usage(value: Any) -> dict[str, Any] | None:
    return asdict(value) if value is not None else None


def _timings(value: Any) -> dict[str, Any] | None:
    return asdict(value) if value is not None else None


def evaluate_model(
    client: OpenAICompatibleLLMClient,
    suite: Mapping[str, Any],
    query_gate: QueryGate,
    *,
    clock: Callable[[], float] = time.perf_counter,
    evaluated_at: datetime | None = None,
) -> dict[str, Any]:
    if suite.get("schemaVersion") != EVALUATION_CASE_SCHEMA_VERSION:
        raise ValueError("unsupported LLM evaluation case schema")
    thresholds = suite["thresholds"]
    max_wall = float(thresholds["maxCaseWallSeconds"])
    minimum_korean = int(thresholds["minimumKoreanCharacters"])
    required_terms = tuple(thresholds["requiredKoreanTerms"])
    if max_wall <= 0 or minimum_korean <= 0 or not required_terms:
        raise ValueError("LLM evaluation thresholds are invalid")

    case_ids = [case["caseId"] for case in suite["cases"]]
    if len(case_ids) != len(set(case_ids)):
        raise ValueError("LLM evaluation case IDs must be unique")

    results: list[dict[str, Any]] = []
    for case in suite["cases"]:
        started = clock()
        try:
            if case["kind"] == "typeql":
                proposal = client.propose_typeql(
                    objective=case["objective"],
                    scope_id=case["scopeId"],
                    available_evidence=case["availableEvidence"],
                )
                gate = query_gate.assess(proposal.query)
                elapsed = clock() - started
                gates = {
                    "structuredOutput": True,
                    "scopeExact": proposal.scope_id == case["scopeId"],
                    "evidenceFidelity": set(proposal.evidence_locators).issubset(
                        case["availableEvidence"]
                    ),
                    "parsed": gate.parsed,
                    "schemaChecked": gate.schema_checked,
                    "readOnly": gate.read_only,
                    "fixtureChecked": gate.fixture_checked,
                    "latency": elapsed <= max_wall,
                }
                result = {
                    "caseId": case["caseId"],
                    "kind": case["kind"],
                    "passed": all(gates.values()),
                    "wallSeconds": round(elapsed, 6),
                    "gates": gates,
                    "gateReasons": list(gate.reasons),
                    "proposal": {
                        "query": proposal.query,
                        "scopeId": proposal.scope_id,
                        "evidenceLocators": list(proposal.evidence_locators),
                        "causalClaim": proposal.causal_claim,
                    },
                    "responseSha256": proposal.response_sha256,
                    "servedModel": proposal.served_model,
                    "usage": _usage(proposal.usage),
                    "timings": _timings(proposal.timings),
                }
            elif case["kind"] == "rca":
                proposal = client.propose_rca(
                    objective=case["objective"],
                    scope_id=case["scopeId"],
                    available_evidence=case["availableEvidence"],
                    available_counterfactuals=case["availableCounterfactuals"],
                )
                elapsed = clock() - started
                korean_text = " ".join(
                    [proposal.summary_ko]
                    + [item.statement_ko for item in proposal.hypotheses]
                )
                korean_characters = len(_HANGUL.findall(korean_text))
                cited_counterfactuals = {
                    item.counterfactual_test_id
                    for item in proposal.hypotheses
                    if item.counterfactual_test_id is not None
                }
                counterfactual_gate = (
                    bool(cited_counterfactuals)
                    if case.get("requireCounterfactual", False)
                    else True
                )
                gates = {
                    "structuredOutput": True,
                    "scopeExact": proposal.scope_id == case["scopeId"],
                    "evidenceFidelity": all(
                        set(item.evidence_locators).issubset(case["availableEvidence"])
                        for item in proposal.hypotheses
                    ),
                    "counterfactualFidelity": cited_counterfactuals.issubset(
                        case["availableCounterfactuals"]
                    )
                    and counterfactual_gate,
                    "boundedClaims": all(
                        item.claim_status in {"hypothesis", "unresolved"}
                        for item in proposal.hypotheses
                    ),
                    "dependencyBoundary": (
                        proposal.dependency_interpretation == "context-only"
                    ),
                    "korean": korean_characters >= minimum_korean
                    and all(term in proposal.summary_ko for term in required_terms),
                    "latency": elapsed <= max_wall,
                }
                result = {
                    "caseId": case["caseId"],
                    "kind": case["kind"],
                    "passed": all(gates.values()),
                    "wallSeconds": round(elapsed, 6),
                    "gates": gates,
                    "koreanCharacters": korean_characters,
                    "proposal": {
                        "scopeId": proposal.scope_id,
                        "summaryKo": proposal.summary_ko,
                        "dependencyInterpretation": proposal.dependency_interpretation,
                        "hypotheses": [
                            {
                                "statementKo": item.statement_ko,
                                "claimStatus": item.claim_status,
                                "evidenceLocators": list(item.evidence_locators),
                                "counterfactualTestId": item.counterfactual_test_id,
                            }
                            for item in proposal.hypotheses
                        ],
                    },
                    "responseSha256": proposal.response_sha256,
                    "servedModel": proposal.served_model,
                    "usage": _usage(proposal.usage),
                    "timings": _timings(proposal.timings),
                }
            else:
                raise ValueError(f"unsupported LLM evaluation case kind: {case['kind']}")
        except Exception as error:  # release evidence must record fail-closed behavior
            elapsed = clock() - started
            result = {
                "caseId": case["caseId"],
                "kind": case.get("kind"),
                "passed": False,
                "wallSeconds": round(elapsed, 6),
                "errorType": type(error).__name__,
                "error": str(error),
            }
        results.append(result)

    passed = sum(1 for result in results if result["passed"])
    timestamp = evaluated_at or datetime.now(UTC)
    return {
        "schemaVersion": "groot-llm-evaluation-result/0.3.0",
        "profile": suite["profile"],
        "evaluatedAt": timestamp.isoformat(),
        "requestedModel": client.settings.model,
        "reasoningEnabled": client.settings.reasoning_enabled,
        "thresholds": dict(thresholds),
        "summary": {
            "totalCases": len(results),
            "passedCases": passed,
            "failedCases": len(results) - passed,
            "gateStatus": "passed" if passed == len(results) else "failed",
        },
        "cases": results,
    }
