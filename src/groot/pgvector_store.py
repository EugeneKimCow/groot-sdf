"""Reproducible pgvector projection over immutable received documents."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

from groot.retrieval import (
    SearchResult,
    SparseVectorIndex,
    vectorize_text,
)


@dataclass(frozen=True)
class PgVectorRecord:
    document_id: str
    locator: str
    source_sha256: str
    score: float


def _vector_literal(vector: list[float]) -> str:
    if len(vector) != 16:
        raise ValueError("pgvector projection requires exactly 16 dimensions")
    return "[" + ",".join(format(float(value), ".8f") for value in vector) + "]"


class PgVectorDocumentRepository:
    """Own only the disposable document-vector projection, never source documents."""

    def __init__(self, connection: object) -> None:
        self.connection = connection

    def initialize(self, schema_path: Path) -> None:
        self.connection.execute(schema_path.read_text(encoding="utf-8"))
        self.connection.commit()

    def rebuild(self, index: SparseVectorIndex) -> str:
        payload = index.payload
        projection_version = str(payload["projectionVersion"])
        vocabulary = payload["vocabulary"]
        if len(vocabulary) != 16:
            raise ValueError("pgvector projection requires the locked vocabulary")
        with self.connection.transaction():
            self.connection.execute(
                """
                DELETE FROM groot_projection.document_vector_projection
                WHERE projection_version = %s
                """,
                (projection_version,),
            )
            self.connection.execute(
                """
                INSERT INTO groot_projection.document_vector_projection
                  (projection_version, projection_fingerprint,
                   source_manifest_sha256, dimensions, vocabulary)
                VALUES (%s, %s, %s, %s, %s::jsonb)
                """,
                (
                    projection_version,
                    index.fingerprint,
                    payload["sourceManifestSha256"],
                    len(vocabulary),
                    json.dumps(vocabulary, ensure_ascii=False),
                ),
            )
            for document in payload["documents"]:
                self.connection.execute(
                    """
                    INSERT INTO groot_projection.document_vector
                      (projection_version, document_id, locator,
                       source_sha256, embedding)
                    VALUES (%s, %s, %s, %s, %s::vector)
                    """,
                    (
                        projection_version,
                        document["documentId"],
                        document["locator"],
                        document["sourceSha256"],
                        _vector_literal(document["vector"]),
                    ),
                )
        return self.stored_fingerprint(projection_version)

    def stored_fingerprint(self, projection_version: str) -> str:
        row = self.connection.execute(
            """
            SELECT projection_fingerprint
            FROM groot_projection.document_vector_projection
            WHERE projection_version = %s
            """,
            (projection_version,),
        ).fetchone()
        if row is None:
            raise LookupError("pgvector projection does not exist")
        return str(row[0])

    def search(
        self,
        projection_version: str,
        query: str,
        *,
        limit: int = 5,
    ) -> tuple[PgVectorRecord, ...]:
        if not 1 <= limit <= 100:
            raise ValueError("vector search limit must be between 1 and 100")
        vector = vectorize_text(query)
        if not any(vector):
            raise ValueError("vector search query contains no indexed vocabulary")
        rows = self.connection.execute(
            """
            SELECT document_id, locator, source_sha256,
                   1 - (embedding <=> %s::vector) AS score
            FROM groot_projection.document_vector
            WHERE projection_version = %s
            ORDER BY embedding <=> %s::vector, document_id
            LIMIT %s
            """,
            (
                _vector_literal(vector),
                projection_version,
                _vector_literal(vector),
                limit,
            ),
        ).fetchall()
        return tuple(
            PgVectorRecord(
                document_id=str(row[0]),
                locator=str(row[1]),
                source_sha256=str(row[2]),
                score=round(float(row[3]), 8),
            )
            for row in rows
        )

    def as_search_results(
        self,
        projection_version: str,
        query: str,
        *,
        limit: int = 5,
    ) -> tuple[SearchResult, ...]:
        return tuple(
            SearchResult(item.document_id, item.locator, item.score)
            for item in self.search(projection_version, query, limit=limit)
        )
