#!/usr/bin/env python3
"""Rebuild the deterministic v0.2 Neo4j projection in the live service."""

from __future__ import annotations

import os
from pathlib import Path

from neo4j import GraphDatabase

from groot.aas import AasPackageValidator
from groot.aas_mapping import AasMapper
from groot.projection import Neo4jProjectionRepository, build_projection


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    document = AasPackageValidator(
        PROJECT_ROOT / "aas/schema/aas-v3.2.0.json"
    ).load_and_validate(
        PROJECT_ROOT / "aas/packages/v0.2.0/supplier-cell-material.aasx"
    )
    batch = AasMapper(PROJECT_ROOT / "aas/mappings/v0.2.0.json").map(document)
    snapshot = build_projection(batch)
    driver = GraphDatabase.driver(
        os.environ.get("NEO4J_URI", "bolt://localhost:7687"),
        auth=(
            os.environ.get("NEO4J_USERNAME", "neo4j"),
            os.environ.get("NEO4J_PASSWORD", "groot-local"),
        ),
    )
    try:
        driver.verify_connectivity()
        fingerprint = Neo4jProjectionRepository(driver).rebuild(snapshot)
    finally:
        driver.close()
    print(f"loaded Neo4j projection fingerprint={fingerprint}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
