#!/usr/bin/env python3
"""Evaluate bounded local-LLM intent routing against live governed queries."""

from __future__ import annotations

from datetime import UTC, datetime
import json
from pathlib import Path
import time

from groot.query_intent import build_local_llm_intent_resolver
from groot.query_runtime import LiveQueryRuntime


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CASES = (
    (
        "INTENT-AFFECTED-SCOPE",
        "공급자 소재 지연의 영향을 받는 제품, 공장, 고객, 기간은 무엇입니까?",
        "CQ-02",
    ),
    (
        "INTENT-PLAN-LINEAGE",
        "원래 계획에서 이어지는 후속 계획 버전을 알려주세요.",
        "CQ-05",
    ),
    (
        "INTENT-DEPENDENCY-BOUNDARY",
        "공급 위험 경로는 단순 의존성입니까, 검토된 인과 주장입니까?",
        "CQ-07",
    ),
    (
        "INTENT-RD-CHANGE-RISK",
        "R&D 소재 변경이 과거 실패 조건을 다시 도입합니까?",
        "CQ-11",
    ),
)


def main() -> int:
    results = []
    with LiveQueryRuntime(PROJECT_ROOT) as service:
        service.intent_resolver = build_local_llm_intent_resolver(service.catalog)
        for case_id, question, expected_cq in CASES:
            started = time.perf_counter()
            try:
                response = service.query_text(question)
                wall_seconds = round(time.perf_counter() - started, 6)
                routing = response["request"]["routing"]
                gates = {
                    "selectedExpectedCq": response["request"]["cqId"] == expected_cq,
                    "catalogOnly": routing["cqId"] in service.catalog.entries,
                    "noRawQuery": "query" not in routing,
                    "noParameters": "parameters" not in routing,
                    "untrustedBoundary": (
                        routing["trustStatus"] == "untrusted-intent-proposal"
                    ),
                    "liveVerification": response["verification"]["status"] == "passed",
                    "noAutonomousAuthority": (
                        response["authority"]["autonomousExecutionAllowed"] is False
                    ),
                    "latency": wall_seconds <= 10.0,
                }
                result = {
                    "caseId": case_id,
                    "question": question,
                    "expectedCqId": expected_cq,
                    "selectedCqId": response["request"]["cqId"],
                    "passed": all(gates.values()),
                    "wallSeconds": wall_seconds,
                    "gates": gates,
                    "routing": routing,
                    "livePlanes": response["verification"]["livePlanes"],
                    "answerFingerprint": response["fingerprint"],
                }
            except Exception as error:
                result = {
                    "caseId": case_id,
                    "question": question,
                    "expectedCqId": expected_cq,
                    "passed": False,
                    "wallSeconds": round(time.perf_counter() - started, 6),
                    "errorType": type(error).__name__,
                    "error": str(error),
                }
            results.append(result)
    passed = sum(result["passed"] for result in results)
    payload = {
        "schemaVersion": "groot-query-intent-evaluation/0.5.0",
        "evaluatedAt": datetime.now(UTC).isoformat(),
        "profile": "local-qwen35-bounded-query-intent",
        "thresholds": {"maxCaseWallSeconds": 10.0},
        "summary": {
            "totalCases": len(results),
            "passedCases": passed,
            "failedCases": len(results) - passed,
            "gateStatus": "passed" if passed == len(results) else "failed",
        },
        "cases": results,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
