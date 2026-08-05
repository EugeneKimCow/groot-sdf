#!/usr/bin/env python3
"""Create a reproducible TypeDB projection through the v0.4 release."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path

from typedb.driver import Credentials, DriverOptions, DriverTlsConfig, TransactionType, TypeDB

from groot.aas import AasPackageValidator
from groot.aas_mapping import AasMapper
from groot.rd import load_rd_scenario
from groot.release import load_release_manifest
from groot.scenario import load_locked_scenario
from groot.typedb_aas import AasTypeDBRepository
from groot.typedb_rca import SopTypeDBRepository
from groot.typedb_rd import RdTypeDBRepository


PROJECT_ROOT = Path(__file__).resolve().parents[1]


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
    parser.add_argument("--db", default="groot_v0_4_replay")
    parser.add_argument(
        "--recreate",
        action="store_true",
        help="delete and rebuild only the explicitly named replay database",
    )
    args = parser.parse_args()
    if not args.db.strip():
        raise SystemExit("--db must be non-empty")

    load_release_manifest(PROJECT_ROOT, "releases/v0.3.0/manifest.json")
    load_release_manifest(PROJECT_ROOT, "releases/v0.4.0/manifest.json")
    driver = connect()
    try:
        exists = driver.databases.contains(args.db)
        if exists and not args.recreate:
            raise SystemExit(
                f"database {args.db!r} already exists; pass --recreate explicitly"
            )
        if exists:
            driver.databases.get(args.db).delete()
        driver.databases.create(args.db)

        schema_tx = driver.transaction(args.db, TransactionType.SCHEMA)
        try:
            modules = sorted((PROJECT_ROOT / "typedb/schema").glob("*.tql"))
            for module in modules:
                schema_tx.query(module.read_text(encoding="utf-8")).resolve()
            schema_tx.commit()
        finally:
            if schema_tx.is_open():
                schema_tx.close()

        aas_document = AasPackageValidator(
            PROJECT_ROOT / "aas/schema/aas-v3.2.0.json"
        ).load_and_validate(
            PROJECT_ROOT / "aas/packages/v0.2.0/supplier-cell-material.aasx"
        )
        aas_batch = AasMapper(
            PROJECT_ROOT / "aas/mappings/v0.2.0.json"
        ).map(aas_document)
        AasTypeDBRepository(driver, args.db).ingest(aas_batch)

        sop_package = load_locked_scenario(PROJECT_ROOT)
        sop_manifest = PROJECT_ROOT / "scenarios/v0.3.0/manifest.json"
        ledger = json.loads(
            (PROJECT_ROOT / "evidence-ledger/v0.3.0/assessment.json").read_text(
                encoding="utf-8"
            )
        )
        SopTypeDBRepository(driver, args.db).ingest(
            sop_package,
            scenario_manifest_sha256=sha256(sop_manifest.read_bytes()).hexdigest(),
            ledger_fingerprint=ledger["fingerprint"],
        )
        RdTypeDBRepository(driver, args.db).ingest(load_rd_scenario(PROJECT_ROOT))
    finally:
        driver.close()

    print(f"loaded AAS, v0.3 RCA, and v0.4 R&D projections into {args.db}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
