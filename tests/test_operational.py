from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import unittest

from groot.operational import build_operational_snapshot
from groot.scenario import load_locked_scenario


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class OperationalSnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.package = load_locked_scenario(PROJECT_ROOT)
        manifest = PROJECT_ROOT / "scenarios/v0.3.0/manifest.json"
        cls.snapshot = build_operational_snapshot(
            cls.package,
            manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),
        )

    def test_postgres_snapshot_contains_operational_facts_not_semantic_claims(self) -> None:
        self.assertEqual(self.snapshot.payload["commitment"]["committedQuantity"], 1000)
        self.assertEqual(self.snapshot.payload["supply"]["delayedQuantity"], 400)
        self.assertEqual(self.snapshot.payload["production"]["gapQuantity"], 400)
        serialized = self.snapshot.canonical_json()
        self.assertNotIn("causalAssessments", serialized)
        self.assertNotIn("rootCauseClaimId", serialized)

    def test_operational_snapshot_is_reproducible(self) -> None:
        manifest = PROJECT_ROOT / "scenarios/v0.3.0/manifest.json"
        rebuilt = build_operational_snapshot(
            self.package,
            manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),
        )
        self.assertEqual(rebuilt.fingerprint, self.snapshot.fingerprint)
        self.assertEqual(rebuilt.canonical_json(), self.snapshot.canonical_json())


if __name__ == "__main__":
    unittest.main()
