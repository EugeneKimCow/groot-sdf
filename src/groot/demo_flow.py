"""Executable S&OP and R&D end-to-end demo flows."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Mapping

from groot.query_service import GovernedQueryService


DEMO_FLOW_SCHEMA_VERSION = "groot-demo-flows/0.5.0"
DEMO_RESULT_SCHEMA_VERSION = "groot-demo-results/0.5.0"


def load_demo_flows(
    project_root: Path,
    relative_path: str = "demo/v0.5.0/flows.json",
) -> dict[str, Any]:
    root = project_root.resolve()
    path = (root / relative_path).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("demo flow path is invalid")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schemaVersion") != DEMO_FLOW_SCHEMA_VERSION:
        raise ValueError("unsupported demo flow schema")
    flows = payload.get("flows", [])
    flow_ids = [flow.get("flowId") for flow in flows]
    if len(flows) != 2 or len(flow_ids) != len(set(flow_ids)):
        raise ValueError("demo requires exactly two unique flows")
    allowed_cqs = {f"CQ-{number:02d}" for number in range(1, 13)}
    for flow in flows:
        if not flow.get("steps"):
            raise ValueError("demo flow requires steps")
        if any(step.get("cqId") not in allowed_cqs for step in flow["steps"]):
            raise ValueError("demo flow references an unknown competency question")
        if any(not isinstance(step.get("parameters"), dict) for step in flow["steps"]):
            raise ValueError("demo flow parameters must be objects")
    return payload


class DemoFlowRunner:
    def __init__(
        self,
        project_root: Path,
        service: GovernedQueryService,
    ) -> None:
        self.project_root = project_root.resolve()
        self.service = service
        self.definition = load_demo_flows(self.project_root)

    def run(self, flow_id: str | None = None) -> dict[str, Any]:
        selected = [
            flow
            for flow in self.definition["flows"]
            if flow_id is None or flow["flowId"] == flow_id
        ]
        if not selected:
            raise KeyError(f"unknown demo flow: {flow_id}")
        results = []
        for flow in selected:
            answers = [
                self.service.execute(step["cqId"], step["parameters"])
                for step in flow["steps"]
            ]
            self._validate_outcome(flow["flowId"], answers)
            results.append(
                {
                    "flowId": flow["flowId"],
                    "titleKo": flow["titleKo"],
                    "status": "passed",
                    "steps": [
                        {
                            "cqId": answer["request"]["cqId"],
                            "summaryKo": answer["summaryKo"],
                            "logicalAsOf": answer["logicalAsOf"],
                            "causalStatus": answer["causalStatus"],
                            "authority": answer["authority"],
                            "evidence": answer["evidence"],
                            "answerFingerprint": answer["fingerprint"],
                            "verification": answer["verification"],
                        }
                        for answer in answers
                    ],
                }
            )
        payload: dict[str, Any] = {
            "schemaVersion": DEMO_RESULT_SCHEMA_VERSION,
            "datasetId": self.definition["datasetId"],
            "flows": results,
        }
        canonical = json.dumps(
            payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        payload["fingerprint"] = sha256(canonical.encode("utf-8")).hexdigest()
        return payload

    @staticmethod
    def _by_cq(answers: list[Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
        return {answer["request"]["cqId"]: answer for answer in answers}

    def _validate_outcome(
        self,
        flow_id: str,
        answers: list[Mapping[str, Any]],
    ) -> None:
        by_cq = self._by_cq(answers)
        if flow_id == "SOP-RCA-END-TO-END":
            valid = all(
                (
                    by_cq["CQ-02"]["answer"]["products"] == ["FG-PCV-N78-12S"],
                    by_cq["CQ-03"]["answer"]["qualified"] is False,
                    by_cq["CQ-04"]["answer"]["activePlanId"]
                    == "SOP-PLAN-2026-W29-v1",
                    by_cq["CQ-08"]["answer"]["deviationEliminated"] is True,
                    by_cq["CQ-09"]["authority"]["status"] == "prohibited-option",
                    by_cq["CQ-12"]["answer"]["requiresHumanReview"] is True,
                )
            )
        elif flow_id == "RD-CHANGE-RISK-END-TO-END":
            valid = all(
                (
                    by_cq["CQ-07"]["causalStatus"] == "dependency-only",
                    by_cq["CQ-11"]["answer"]["causalConclusion"] is False,
                    by_cq["CQ-11"]["answer"]["transferStatus"]
                    == "unresolved-cross-design",
                    by_cq["CQ-11"]["authority"]["status"] == "approval-required",
                )
            )
        else:
            raise KeyError(f"unknown demo flow: {flow_id}")
        if not valid:
            raise RuntimeError(f"demo flow acceptance failed: {flow_id}")


def canonical_demo_result(payload: Mapping[str, Any]) -> str:
    return json.dumps(
        payload, ensure_ascii=False, indent=2, sort_keys=True
    ) + "\n"
