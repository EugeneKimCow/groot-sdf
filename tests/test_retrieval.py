from pathlib import Path
import unittest

from groot.retrieval import build_document_index


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LEGACY_ROOT = PROJECT_ROOT / "sources/raw/legacy/git-lges-2026"


class DocumentVectorProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = build_document_index(LEGACY_ROOT)

    def test_historical_failure_report_is_top_result_for_locked_query(self) -> None:
        results = self.index.search("고온보존 불합격 고분자량품 잔류 NMP 가스")
        self.assertEqual(results[0].document_id, "DOC-2026-0113")
        self.assertGreater(results[0].score, results[1].score)

    def test_projection_rebuild_is_deterministic(self) -> None:
        rebuilt = build_document_index(LEGACY_ROOT)
        committed = (
            PROJECT_ROOT / "vector-index/projections/v0.4.0.json"
        ).read_text(encoding="utf-8")
        self.assertEqual(rebuilt.fingerprint, self.index.fingerprint)
        self.assertEqual(rebuilt.canonical_json(), self.index.canonical_json())
        self.assertEqual(rebuilt.canonical_json(), committed)

    def test_every_vector_record_retains_received_document_provenance(self) -> None:
        self.assertEqual(len(self.index.payload["documents"]), 5)
        for document in self.index.payload["documents"]:
            self.assertEqual(len(document["sourceSha256"]), 64)
            self.assertEqual(len(document["vector"]), len(self.index.payload["vocabulary"]))


if __name__ == "__main__":
    unittest.main()
