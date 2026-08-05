from __future__ import annotations

import os
from pathlib import Path
import unittest

from neo4j import GraphDatabase
import psycopg
from typedb.driver import Credentials, DriverOptions, DriverTlsConfig, TypeDB

from groot.live_query import LiveQueryVerifier
from groot.query_service import GovernedQueryService


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUN_INTEGRATION = os.environ.get("GROOT_RUN_QUERY_INTEGRATION") == "1"


@unittest.skipUnless(
    RUN_INTEGRATION,
    "set GROOT_RUN_QUERY_INTEGRATION=1 to run governed query integration tests",
)
class GovernedQueryIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.postgres = psycopg.connect(
            host=os.environ.get("POSTGRES_HOST", "localhost"),
            port=int(os.environ.get("POSTGRES_PORT", "5432")),
            dbname=os.environ.get("POSTGRES_DB", "groot"),
            user=os.environ.get("POSTGRES_USER", "groot"),
            password=os.environ.get("POSTGRES_PASSWORD", "groot-local"),
        )
        cls.typedb = TypeDB.driver(
            os.environ.get("TYPEDB_ADDRESS", "localhost:1729"),
            Credentials(
                os.environ.get("TYPEDB_USERNAME", "admin"),
                os.environ.get("TYPEDB_PASSWORD", "password"),
            ),
            DriverOptions(DriverTlsConfig.disabled()),
        )
        cls.neo4j = GraphDatabase.driver(
            os.environ.get("NEO4J_URI", "bolt://localhost:7687"),
            auth=(
                os.environ.get("NEO4J_USERNAME", "neo4j"),
                os.environ.get("NEO4J_PASSWORD", "groot-local"),
            ),
        )
        cls.neo4j.verify_connectivity()
        verifier = LiveQueryVerifier(
            postgres_connection=cls.postgres,
            typedb_driver=cls.typedb,
            typedb_database=os.environ.get("TYPEDB_DEMO_DB", "groot_v0_5_demo"),
            neo4j_driver=cls.neo4j,
        )
        cls.service = GovernedQueryService(PROJECT_ROOT, verifier=verifier)
        cls.addClassCleanup(cls.neo4j.close)
        cls.addClassCleanup(cls.typedb.close)
        cls.addClassCleanup(cls.postgres.close)

    def test_all_catalogued_questions_execute_with_live_verification(self) -> None:
        verified = set()
        for number in range(1, 13):
            response = self.service.execute(f"CQ-{number:02d}")
            self.assertEqual(response["verification"]["status"], "passed")
            verified.update(response["verification"]["livePlanes"])
        self.assertEqual(verified, {"neo4j", "pgvector", "postgres", "typedb"})

    def test_natural_language_rd_question_reaches_live_pgvector_boundary(self) -> None:
        response = self.service.query_text(
            "R&D 소재 변경이 과거 실패 조건을 다시 도입합니까?"
        )
        self.assertEqual(response["request"]["cqId"], "CQ-11")
        self.assertIn("pgvector", response["verification"]["livePlanes"])
        self.assertEqual(response["causalStatus"], "non-causal-condition-match")


if __name__ == "__main__":
    unittest.main()
