from __future__ import annotations

from hashlib import sha256
import os
from pathlib import Path
import unittest

import psycopg

from groot.operational import PostgresOperationalRepository, build_operational_snapshot
from groot.scenario import load_locked_scenario


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUN_INTEGRATION = os.environ.get("GROOT_RUN_POSTGRES_INTEGRATION") == "1"


@unittest.skipUnless(
    RUN_INTEGRATION,
    "set GROOT_RUN_POSTGRES_INTEGRATION=1 to run PostgreSQL integration tests",
)
class PostgresOperationalIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.connection = psycopg.connect(
            host=os.environ.get("POSTGRES_HOST", "localhost"),
            port=int(os.environ.get("POSTGRES_PORT", "5432")),
            dbname=os.environ.get("POSTGRES_DB", "groot"),
            user=os.environ.get("POSTGRES_USER", "groot"),
            password=os.environ.get("POSTGRES_PASSWORD", "groot-local"),
        )
        cls.repository = PostgresOperationalRepository(cls.connection)
        cls.repository.initialize(PROJECT_ROOT / "postgres/schema/v0.3-operational.sql")
        cls.package = load_locked_scenario(PROJECT_ROOT)
        manifest = PROJECT_ROOT / "scenarios/v0.3.0/manifest.json"
        cls.snapshot = build_operational_snapshot(
            cls.package,
            manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),
        )
        cls.addClassCleanup(cls.connection.close)
        cls.addClassCleanup(
            cls.repository.delete,
            cls.package.scenario["scenarioId"],
        )

    def test_delete_and_reload_preserves_operational_fingerprint(self) -> None:
        scenario_id = self.package.scenario["scenarioId"]
        self.repository.replace(self.snapshot)
        first = self.repository.stored_fingerprint(scenario_id)
        self.repository.replace(self.snapshot)
        second = self.repository.stored_fingerprint(scenario_id)

        self.assertEqual(first, self.snapshot.fingerprint)
        self.assertEqual(second, first)

    def test_cross_table_quantities_reproduce_the_locked_gap(self) -> None:
        self.repository.replace(self.snapshot)
        scenario_id = self.package.scenario["scenarioId"]
        row = self.connection.execute(
            """
            SELECT commitment.committed_quantity,
                   supply.available_by_cutoff_quantity,
                   outcome.production_quantity,
                   outcome.shipment_quantity,
                   outcome.gap_quantity
            FROM groot_ops.customer_commitment AS commitment
            JOIN groot_ops.material_supply AS supply USING (scenario_id)
            JOIN groot_ops.production_outcome AS outcome USING (scenario_id)
            WHERE scenario_id = %s
            """,
            (scenario_id,),
        ).fetchone()
        self.assertEqual(row, (1000, 600, 600, 600, 400))


if __name__ == "__main__":
    unittest.main()
