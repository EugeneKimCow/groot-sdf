#!/usr/bin/env python3
"""Load the manifest-verified v0.5 demo data into PostgreSQL."""

from __future__ import annotations

from hashlib import sha256
import os
from pathlib import Path

import psycopg

from groot.demo import DemoOperationalRepository, load_demo_dataset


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
    dataset = load_demo_dataset(PROJECT_ROOT)
    manifest = PROJECT_ROOT / "demo/v0.5.0/manifest.json"
    with connect() as connection:
        repository = DemoOperationalRepository(connection)
        repository.initialize(PROJECT_ROOT / "postgres/schema/v0.5-demo.sql")
        repository.replace(
            dataset,
            manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),
        )
        counts = connection.execute(
            """
            SELECT
              (SELECT count(*) FROM groot_demo.planning_case WHERE dataset_id = %s),
              (SELECT count(*) FROM groot_demo.engineering_case WHERE dataset_id = %s)
            """,
            (dataset.dataset_id, dataset.dataset_id),
        ).fetchone()
    if counts != (4, 3):
        raise SystemExit("stored demo data counts differ from the manifest")
    print(
        f"loaded {dataset.dataset_id} planningCases={counts[0]} "
        f"engineeringCases={counts[1]}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
