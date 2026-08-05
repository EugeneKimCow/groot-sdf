#!/usr/bin/env python3
"""Rebuild and smoke-test the v0.5 pgvector document projection."""

from __future__ import annotations

import os
from pathlib import Path

import psycopg

from groot.pgvector_store import PgVectorDocumentRepository
from groot.retrieval import build_document_index


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LEGACY_ROOT = PROJECT_ROOT / "sources/raw/legacy/git-lges-2026"


def connect():
    return psycopg.connect(
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        dbname=os.environ.get("POSTGRES_DB", "groot"),
        user=os.environ.get("POSTGRES_USER", "groot"),
        password=os.environ.get("POSTGRES_PASSWORD", "groot-local"),
    )


def main() -> int:
    index = build_document_index(LEGACY_ROOT)
    with connect() as connection:
        repository = PgVectorDocumentRepository(connection)
        repository.initialize(PROJECT_ROOT / "postgres/schema/v0.5-vector.sql")
        fingerprint = repository.rebuild(index)
        top = repository.search(
            str(index.payload["projectionVersion"]),
            "고온보존 불합격 고분자량품 잔류 NMP 가스",
            limit=1,
        )[0]
    if fingerprint != index.fingerprint or top.document_id != "DOC-2026-0113":
        raise SystemExit("pgvector projection verification failed")
    print(
        f"loaded pgvector projection fingerprint={fingerprint} "
        f"topDocument={top.document_id}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
