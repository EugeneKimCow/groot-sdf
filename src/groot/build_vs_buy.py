"""Fail-closed validation for the v0.4 build-vs-buy assessment."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlsplit


BUILD_VS_BUY_SCHEMA_VERSION = "groot-build-vs-buy/0.4.0"
OPTIONS = ("groot", "palantir", "hybrid")
ALLOWED_BASIS = {
    "estimate",
    "official-documentation-and-estimate",
    "official-documentation-and-local-measurement",
    "estimate-unvalidated-by-pilot",
    "estimate-with-missing-vendor-quote",
}


def calculate_weighted_scores(evaluation: Mapping[str, Any]) -> dict[str, float]:
    weights = [float(item["weight"]) for item in evaluation["dimensions"]]
    if abs(sum(weights) - 1.0) > 1e-9:
        raise ValueError("build-vs-buy dimension weights must sum to one")
    scores = {option: 0.0 for option in OPTIONS}
    dimensions = set()
    for item in evaluation["dimensions"]:
        if item["dimension"] in dimensions:
            raise ValueError("build-vs-buy dimensions must be unique")
        dimensions.add(item["dimension"])
        if item["basis"] not in ALLOWED_BASIS:
            raise ValueError("build-vs-buy score lacks an allowed evidence basis")
        if set(item["scores"]) != set(OPTIONS):
            raise ValueError("every build-vs-buy dimension must score all options")
        for option, value in item["scores"].items():
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("build-vs-buy scores must be numeric")
            if not 1 <= value <= 5:
                raise ValueError("build-vs-buy scores must use the one-to-five scale")
            scores[option] += float(item["weight"]) * float(value)
    return {option: round(value, 6) for option, value in scores.items()}


def validate_build_vs_buy(evaluation: Mapping[str, Any]) -> None:
    if evaluation.get("schemaVersion") != BUILD_VS_BUY_SCHEMA_VERSION:
        raise ValueError("unsupported build-vs-buy schema")
    if evaluation.get("classification") != "architecture-assessment-not-benchmark":
        raise ValueError("build-vs-buy must not be represented as a benchmark")
    source_ids = set()
    for source in evaluation["officialSources"]:
        if source["sourceId"] in source_ids:
            raise ValueError("build-vs-buy source IDs must be unique")
        source_ids.add(source["sourceId"])
        parsed = urlsplit(source["url"])
        if parsed.scheme != "https" or parsed.hostname != "www.palantir.com":
            raise ValueError("Palantir capability claims require an official source")

    evidence = evaluation["evidenceStatus"]
    if evidence["palantirCommercialQuote"] != "not-obtained":
        raise ValueError("v0.4 evaluation has no governed commercial quote")
    if evidence["palantirPilotOnGrootScenario"] != "unrun":
        raise ValueError("v0.4 evaluation has not run a Palantir pilot")
    if evaluation["tcoAssumptions"]["currencyModel"] != (
        "not-calculated-without-vendor-quote"
    ):
        raise ValueError("monetary TCO cannot be claimed without a vendor quote")

    calculated = calculate_weighted_scores(evaluation)
    if calculated != evaluation["expectedWeightedScores"]:
        raise ValueError("weighted scores differ from declared assumptions")
    recommendation = evaluation["recommendation"]
    if recommendation["status"] != "conditional-no-universal-winner":
        raise ValueError("unrun pilot and missing quote prohibit a universal winner")
    for key in (
        "grootPreferredWhen",
        "palantirPreferredWhen",
        "hybridPreferredWhen",
        "requiredNextEvidence",
    ):
        if not recommendation[key]:
            raise ValueError(f"conditional recommendation is missing {key}")


def load_build_vs_buy(project_root: Path) -> dict[str, Any]:
    path = project_root / "evaluations/v0.4.0-build-vs-buy.json"
    evaluation = json.loads(path.read_text(encoding="utf-8"))
    validate_build_vs_buy(evaluation)
    return evaluation
