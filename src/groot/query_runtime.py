"""Lifecycle wrapper for the live governed-query data-plane connections."""

from __future__ import annotations

import os
from pathlib import Path

from neo4j import GraphDatabase
import psycopg
from typedb.driver import Credentials, DriverOptions, DriverTlsConfig, TypeDB

from groot.live_query import LiveQueryVerifier
from groot.query_service import GovernedQueryService


class LiveQueryRuntime:
    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root.resolve()
        self.postgres = None
        self.typedb = None
        self.neo4j = None
        self.service = None

    def __enter__(self) -> GovernedQueryService:
        try:
            self.postgres = psycopg.connect(
                host=os.environ.get("POSTGRES_HOST", "localhost"),
                port=int(os.environ.get("POSTGRES_PORT", "5432")),
                dbname=os.environ.get("POSTGRES_DB", "groot"),
                user=os.environ.get("POSTGRES_USER", "groot"),
                password=os.environ.get("POSTGRES_PASSWORD", "groot-local"),
            )
            self.typedb = TypeDB.driver(
                os.environ.get("TYPEDB_ADDRESS", "localhost:1729"),
                Credentials(
                    os.environ.get("TYPEDB_USERNAME", "admin"),
                    os.environ.get("TYPEDB_PASSWORD", "password"),
                ),
                DriverOptions(DriverTlsConfig.disabled()),
            )
            self.neo4j = GraphDatabase.driver(
                os.environ.get("NEO4J_URI", "bolt://localhost:7687"),
                auth=(
                    os.environ.get("NEO4J_USERNAME", "neo4j"),
                    os.environ.get("NEO4J_PASSWORD", "groot-local"),
                ),
            )
            self.neo4j.verify_connectivity()
            verifier = LiveQueryVerifier(
                postgres_connection=self.postgres,
                typedb_driver=self.typedb,
                typedb_database=os.environ.get(
                    "TYPEDB_DEMO_DB", "groot_v0_5_demo"
                ),
                neo4j_driver=self.neo4j,
            )
            self.service = GovernedQueryService(
                self.project_root, verifier=verifier
            )
            return self.service
        except Exception:
            self.close()
            raise

    def close(self) -> None:
        if self.neo4j is not None:
            self.neo4j.close()
            self.neo4j = None
        if self.typedb is not None:
            self.typedb.close()
            self.typedb = None
        if self.postgres is not None:
            self.postgres.close()
            self.postgres = None

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
