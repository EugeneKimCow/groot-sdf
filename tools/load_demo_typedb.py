#!/usr/bin/env python3
"""Create the full v0.5 TypeDB demo projection from verified inputs."""

from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path

from groot.demo import load_demo_dataset
from groot.typedb_demo import DemoTypeDBRepository
from load_release_typedb import (
    PROJECT_ROOT,
    connect,
    load_release_projection,
    prepare_database,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="groot_v0_5_demo")
    parser.add_argument("--recreate", action="store_true")
    args = parser.parse_args()
    if not args.db.strip():
        raise SystemExit("--db must be non-empty")
    dataset = load_demo_dataset(PROJECT_ROOT)
    manifest = Path(PROJECT_ROOT / "demo/v0.5.0/manifest.json")
    driver = connect()
    try:
        try:
            prepare_database(driver, args.db, recreate=args.recreate)
        except ValueError as error:
            raise SystemExit(str(error)) from error
        load_release_projection(driver, args.db)
        DemoTypeDBRepository(driver, args.db).ingest(
            dataset,
            manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),
        )
    finally:
        driver.close()
    print(f"loaded release and v0.5 demo projections into {args.db}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
