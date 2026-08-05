#!/usr/bin/env python3
"""Rebuild the committed v0.2 property-graph projection from authoritative inputs."""

from __future__ import annotations

import argparse
from pathlib import Path

from groot.aas import AasPackageValidator
from groot.aas_mapping import AasMapper
from groot.projection import build_projection


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--package",
        type=Path,
        default=PROJECT_ROOT / "aas/packages/v0.2.0/supplier-cell-material.aasx",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "property-graph/projections/v0.2.0.json",
    )
    args = parser.parse_args()
    document = AasPackageValidator(
        PROJECT_ROOT / "aas/schema/aas-v3.2.0.json"
    ).load_and_validate(args.package)
    batch = AasMapper(PROJECT_ROOT / "aas/mappings/v0.2.0.json").map(document)
    snapshot = build_projection(batch)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(snapshot.canonical_json(), encoding="utf-8")
    print(f"wrote {args.output} ({snapshot.fingerprint})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
