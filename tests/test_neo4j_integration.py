from __future__ import annotations

import os
from pathlib import Path
import unittest

from neo4j import GraphDatabase

from groot.aas import AasPackageValidator
from groot.aas_mapping import AasMapper
from groot.projection import Neo4jProjectionRepository, build_projection


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUN_INTEGRATION = os.environ.get("GROOT_RUN_NEO4J_INTEGRATION") == "1"


@unittest.skipUnless(
    RUN_INTEGRATION,
    "set GROOT_RUN_NEO4J_INTEGRATION=1 to run Neo4j integration tests",
)
class Neo4jIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.driver = GraphDatabase.driver(
            os.environ.get("NEO4J_URI", "bolt://localhost:7687"),
            auth=(
                os.environ.get("NEO4J_USERNAME", "neo4j"),
                os.environ.get("NEO4J_PASSWORD", "groot-local"),
            ),
        )
        cls.driver.verify_connectivity()
        cls.addClassCleanup(cls.driver.close)

    def test_delete_and_rebuild_has_identical_fingerprint(self) -> None:
        document = AasPackageValidator(
            PROJECT_ROOT / "aas/schema/aas-v3.2.0.json"
        ).load_and_validate(
            PROJECT_ROOT / "aas/packages/v0.2.0/supplier-cell-material.aasx"
        )
        batch = AasMapper(PROJECT_ROOT / "aas/mappings/v0.2.0.json").map(document)
        snapshot = build_projection(batch)
        repository = Neo4jProjectionRepository(self.driver)
        first = repository.rebuild(snapshot)
        second = repository.rebuild(snapshot)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
