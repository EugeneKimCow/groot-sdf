from __future__ import annotations

import os
from pathlib import Path
import unittest

import psycopg

from groot.pgvector_store import PgVectorDocumentRepository
from groot.retrieval import build_document_index


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LEGACY_ROOT = PROJECT_ROOT / "sources/raw/legacy/git-lges-2026"
RUN_INTEGRATION = os.environ.get("GROOT_RUN_PGVECTOR_INTEGRATION") == "1"


@unittest.skipUnless(
    RUN_INTEGRATION,
    "set GROOT_RUN_PGVECTOR_INTEGRATION=1 to run pgvector integration tests",
)
class PgVectorIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.connection = psycopg.connect(
            host=os.environ.get("POSTGRES_HOST", "localhost"),
            port=int(os.environ.get("POSTGRES_PORT", "5432")),
            dbname=os.environ.get("POSTGRES_DB", "groot"),
            user=os.environ.get("POSTGRES_USER", "groot"),
            password=os.environ.get("POSTGRES_PASSWORD", "groot-local"),
        )
        cls.repository = PgVectorDocumentRepository(cls.connection)
        cls.repository.initialize(PROJECT_ROOT / "postgres/schema/v0.5-vector.sql")
        cls.index = build_document_index(LEGACY_ROOT)
        cls.addClassCleanup(cls.connection.close)

    def test_pgvector_extension_is_pinned_and_available(self) -> None:
        row = self.connection.execute(
            "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
        ).fetchone()
        self.assertEqual(row, ("0.8.2",))

    def test_rebuild_is_idempotent_and_preserves_source_provenance(self) -> None:
        first = self.repository.rebuild(self.index)
        second = self.repository.rebuild(self.index)
        self.assertEqual(first, self.index.fingerprint)
        self.assertEqual(second, first)
        count = self.connection.execute(
            """
            SELECT count(*), count(DISTINCT source_sha256)
            FROM groot_projection.document_vector
            WHERE projection_version = %s
            """,
            (self.index.payload["projectionVersion"],),
        ).fetchone()
        self.assertEqual(count, (5, 5))

    def test_pgvector_and_reference_search_return_the_same_top_document(self) -> None:
        self.repository.rebuild(self.index)
        query = "고온보존 불합격 고분자량품 잔류 NMP 가스"
        expected = self.index.search(query)[0]
        actual = self.repository.search(
            str(self.index.payload["projectionVersion"]), query, limit=1
        )[0]
        self.assertEqual(actual.document_id, expected.document_id)
        self.assertEqual(actual.document_id, "DOC-2026-0113")
        # pgvector stores `vector` elements as float32 while the reference path
        # computes with Python floats. Ranking must be identical; score drift is
        # bounded to single-precision rounding.
        self.assertAlmostEqual(actual.score, expected.score, delta=1e-6)

    def test_zero_vocabulary_query_fails_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "no indexed vocabulary"):
            self.repository.search(
                str(self.index.payload["projectionVersion"]),
                "completely unrelated token",
            )


if __name__ == "__main__":
    unittest.main()
