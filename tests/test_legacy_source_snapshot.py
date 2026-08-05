from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_ROOT = (
    PROJECT_ROOT / "sources" / "raw" / "legacy" / "git-lges-2026"
)
MANIFEST_PATH = SNAPSHOT_ROOT / "manifest.json"
EXPECTED_MANIFEST_SHA256 = (
    "561aeca265139e3bc4c8518cada496d45d200d64bfb366c065c9194b29cf26fc"
)


class LegacySourceSnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    def test_manifest_is_the_received_legacy_manifest(self) -> None:
        digest = hashlib.sha256(MANIFEST_PATH.read_bytes()).hexdigest()
        self.assertEqual(digest, EXPECTED_MANIFEST_SHA256)
        self.assertEqual(len(self.manifest["sources"]), 31)
        self.assertEqual(self.manifest["logical_ts"], "2026-07-05T00:00:00+09:00")

    def test_all_declared_sources_exist_and_match_sha256(self) -> None:
        root = SNAPSHOT_ROOT.resolve()

        for source in self.manifest["sources"]:
            with self.subTest(path=source["path"]):
                path = (SNAPSHOT_ROOT / source["path"]).resolve()
                self.assertTrue(path.is_relative_to(root), "source path escapes snapshot")
                self.assertTrue(path.is_file())
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                self.assertEqual(digest, source["sha256"])

    def test_raw_data_contains_only_manifest_declared_sources(self) -> None:
        declared = {
            Path(source["path"])
            for source in self.manifest["sources"]
        }
        data_root = SNAPSHOT_ROOT / "lab0-semantic-fabric" / "data"
        actual = {
            path.relative_to(SNAPSHOT_ROOT)
            for path in data_root.rglob("*")
            if path.is_file()
        }
        self.assertEqual(actual, declared)

    def test_csv_row_counts_match_the_manifest(self) -> None:
        csv_sources = [
            source
            for source in self.manifest["sources"]
            if Path(source["path"]).suffix == ".csv"
        ]
        self.assertEqual(len(csv_sources), 26)

        for source in csv_sources:
            with self.subTest(path=source["path"]):
                path = SNAPSHOT_ROOT / source["path"]
                with path.open(encoding="utf-8", newline="") as handle:
                    rows = sum(1 for _ in csv.reader(handle)) - 1
                self.assertEqual(rows, source["rows"])

    def test_documents_are_declared_as_single_source_records(self) -> None:
        documents = [
            source
            for source in self.manifest["sources"]
            if Path(source["path"]).suffix == ".md"
        ]
        self.assertEqual(len(documents), 5)
        self.assertTrue(all(source["rows"] == 1 for source in documents))

    def test_derived_duckdb_snapshots_are_not_imported(self) -> None:
        self.assertEqual(list(SNAPSHOT_ROOT.rglob("*.duckdb")), [])


if __name__ == "__main__":
    unittest.main()
