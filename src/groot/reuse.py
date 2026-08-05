"""Validate measured v0.4 contract reuse without counting undocumented claims."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping


REUSE_SCHEMA_VERSION = "groot-contract-reuse-evaluation/0.4.0"


def validate_reuse_evaluation(
    project_root: Path,
    evaluation: Mapping[str, Any],
) -> None:
    if evaluation.get("schemaVersion") != REUSE_SCHEMA_VERSION:
        raise ValueError("unsupported contract reuse evaluation schema")
    required = evaluation["requiredContractFamilies"]
    names = [item["contract"] for item in required]
    if len(names) != len(set(names)):
        raise ValueError("contract reuse families must be unique")
    expected_families = {
        "canonical-identity",
        "evidence-provenance",
        "norm-boundary",
        "authority-boundary",
        "immutable-replay",
    }
    if set(names) != expected_families:
        raise ValueError("required contract reuse families are incomplete")
    if any(item["status"] != "reused" for item in required):
        raise ValueError("all required v0.4 contract families must be reused")
    for item in (*required, *evaluation["newCapabilities"]):
        implementation = (project_root / item["implementation"]).resolve()
        if not implementation.is_relative_to(project_root.resolve()):
            raise ValueError("reuse implementation path escapes project root")
        if not implementation.is_file():
            raise ValueError(f"reuse implementation is missing: {item['implementation']}")

    metrics = evaluation["metrics"]
    reused = len(required)
    new = len(evaluation["newCapabilities"])
    total = reused + new
    expected = {
        "requiredContractFamilies": reused,
        "reusedRequiredContractFamilies": reused,
        "requiredContractReuseRate": 1.0,
        "totalEvaluatedCapabilities": total,
        "reusedCapabilities": reused,
        "newCapabilities": new,
        "overallReuseRate": round(reused / total, 6),
    }
    if metrics != expected:
        raise ValueError("contract reuse metrics do not match declared capabilities")


def load_reuse_evaluation(project_root: Path) -> dict[str, Any]:
    path = project_root / "evaluations/v0.4.0-contract-reuse.json"
    evaluation = json.loads(path.read_text(encoding="utf-8"))
    validate_reuse_evaluation(project_root, evaluation)
    return evaluation
