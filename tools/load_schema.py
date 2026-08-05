#!/usr/bin/env python3
"""Load and commit all GROOT TypeDB 3.x schema modules in filename order."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from typedb.driver import Credentials, DriverOptions, DriverTlsConfig, TransactionType, TypeDB


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = PROJECT_ROOT / "typedb" / "schema"


def connect():
    return TypeDB.driver(
        os.environ.get("TYPEDB_ADDRESS", "localhost:1729"),
        Credentials(
            os.environ.get("TYPEDB_USERNAME", "admin"),
            os.environ.get("TYPEDB_PASSWORD", "password"),
        ),
        DriverOptions(DriverTlsConfig.disabled()),
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="groot")
    parser.add_argument("--recreate", action="store_true")
    args = parser.parse_args()

    modules = sorted(SCHEMA_DIR.glob("*.tql"))
    if not modules:
        raise SystemExit(f"no schema modules found in {SCHEMA_DIR}")

    driver = connect()
    try:
        exists = driver.databases.contains(args.db)
        if exists and args.recreate:
            driver.databases.get(args.db).delete()
            exists = False
        if not exists:
            driver.databases.create(args.db)

        tx = driver.transaction(args.db, TransactionType.SCHEMA)
        try:
            for module in modules:
                tx.query(module.read_text(encoding="utf-8")).resolve()
            tx.commit()
        finally:
            if tx.is_open():
                tx.close()
    finally:
        driver.close()

    print(f"loaded {len(modules)} schema modules into {args.db}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
