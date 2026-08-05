#!/usr/bin/env python3
"""Load the locked v0.3 operational snapshot into local PostgreSQL."""

from __future__ import annotations

from hashlib import sha256
import os
from pathlib import Path

import psycopg

from groot.operational import PostgresOperationalRepository, build_operational_snapshot
from groot.scenario import load_locked_scenario


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def connect():
    return psycopg.connect(
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        dbname=os.environ.get("POSTGRES_DB", "groot"),
        user=os.environ.get("POSTGRES_USER", "groot"),
        password=os.environ.get("POSTGRES_PASSWORD", "groot-local"),
    )


def main() -> int:
    package = load_locked_scenario(PROJECT_ROOT)
    manifest_path = PROJECT_ROOT / "scenarios/v0.3.0/manifest.json"
    snapshot = build_operational_snapshot(
        package,
        manifest_sha256=sha256(manifest_path.read_bytes()).hexdigest(),
    )
    with connect() as connection:
        repository = PostgresOperationalRepository(connection)
        repository.initialize(PROJECT_ROOT / "postgres/schema/v0.3-operational.sql")
        repository.replace(snapshot)
        stored = repository.stored_fingerprint(package.scenario["scenarioId"])
    if stored != snapshot.fingerprint:
        raise SystemExit("stored PostgreSQL snapshot fingerprint differs")
    print(f"loaded {package.scenario['scenarioId']} fingerprint={stored}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
