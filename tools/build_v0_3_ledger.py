#!/usr/bin/env python3
"""Build the deterministic v0.3 evidence ledger from locked release evidence."""

from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path

from groot.rca import build_rca_ledger, load_json_with_sha256
from groot.scenario import load_locked_scenario


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("model_evaluation", type=Path)
    args = parser.parse_args()
    package = load_locked_scenario(PROJECT_ROOT)
    model_evaluation, model_digest = load_json_with_sha256(args.model_evaluation)
    manifest_path = PROJECT_ROOT / "scenarios/v0.3.0/manifest.json"
    ledger = build_rca_ledger(
        package,
        scenario_manifest_sha256=sha256(manifest_path.read_bytes()).hexdigest(),
        model_evaluation=model_evaluation,
        model_evaluation_sha256=model_digest,
    )
    print(ledger.canonical_json(), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
