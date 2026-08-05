#!/usr/bin/env python3
"""Benchmark the governed, non-thinking GROOT proposal profile."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
import time

from groot.llm import LLMSettings, OpenAICompatibleLLMClient


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--iterations", type=int, default=1)
    args = parser.parse_args()
    if args.iterations <= 0:
        parser.error("--iterations must be positive")

    settings = LLMSettings.from_env()
    client = OpenAICompatibleLLMClient(settings)
    results: list[dict[str, object]] = []
    for iteration in range(1, args.iterations + 1):
        started = time.perf_counter()
        proposal = client.propose_typeql(
            objective="Return a read-only query for material MAT-001.",
            scope_id="material:MAT-001",
            available_evidence=("fixture:typedb/v0_1_valid",),
        )
        results.append(
            {
                "iteration": iteration,
                "wall_seconds": round(time.perf_counter() - started, 6),
                "requested_model": proposal.model,
                "served_model": proposal.served_model,
                "response_sha256": proposal.response_sha256,
                "usage": asdict(proposal.usage) if proposal.usage else None,
                "timings": asdict(proposal.timings) if proposal.timings else None,
            }
        )
    print(
        json.dumps(
            {
                "profile": "groot-structured-typeql-proposal-v1",
                "reasoning_enabled": settings.reasoning_enabled,
                "iterations": results,
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
