"""Reproducible sparse document-vector projection for the narrow v0.4 corpus."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
from typing import Any, Mapping


VECTOR_PROJECTION_VERSION = "groot-sparse-document-vector/0.4.0"
VOCABULARY = (
    "고온보존",
    "불합격",
    "고분자량",
    "잔류",
    "nmp",
    "가스",
    "바인더",
    "건조",
    "용량",
    "두께",
    "원복",
    "전해액",
    "dcir",
    "스웰링",
    "ncm",
    "시험",
)


@dataclass(frozen=True)
class SearchResult:
    document_id: str
    locator: str
    score: float


@dataclass(frozen=True)
class SparseVectorIndex:
    payload: Mapping[str, Any]

    def canonical_json(self) -> str:
        return json.dumps(
            self.payload,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ) + "\n"

    @property
    def fingerprint(self) -> str:
        return sha256(self.canonical_json().encode("utf-8")).hexdigest()

    def search(self, query: str) -> tuple[SearchResult, ...]:
        query_vector = vectorize_text(query)
        results = [
            SearchResult(
                document_id=document["documentId"],
                locator=document["locator"],
                score=round(
                    sum(
                        left * right
                        for left, right in zip(
                            query_vector,
                            document["vector"],
                            strict=True,
                        )
                    ),
                    8,
                ),
            )
            for document in self.payload["documents"]
        ]
        return tuple(
            sorted(results, key=lambda item: (-item.score, item.document_id))
        )


def vectorize_text(text: str) -> list[float]:
    """Create the locked normalized 16-dimensional domain vector."""

    lowered = text.lower()
    counts = [lowered.count(term) for term in VOCABULARY]
    magnitude = math.sqrt(sum(count * count for count in counts))
    if magnitude == 0:
        return [0.0 for _ in counts]
    return [round(count / magnitude, 8) for count in counts]


def build_document_index(legacy_root: Path) -> SparseVectorIndex:
    root = legacy_root.resolve()
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    manifest_sha256 = sha256((root / "manifest.json").read_bytes()).hexdigest()
    documents = []
    for source in manifest["sources"]:
        locator = source["path"]
        if not locator.endswith(".md"):
            continue
        path = (root / locator).resolve()
        if not path.is_relative_to(root):
            raise ValueError("document path escapes legacy snapshot")
        content = path.read_text(encoding="utf-8")
        if sha256(path.read_bytes()).hexdigest() != source["sha256"]:
            raise ValueError("document differs from legacy manifest")
        document_id = path.name.split("_", 1)[0]
        documents.append(
            {
                "documentId": document_id,
                "locator": locator,
                "sourceSha256": source["sha256"],
                "vector": vectorize_text(content),
            }
        )
    payload = {
        "projectionVersion": VECTOR_PROJECTION_VERSION,
        "sourceManifestSha256": manifest_sha256,
        "vocabulary": list(VOCABULARY),
        "documents": sorted(documents, key=lambda item: item["documentId"]),
    }
    return SparseVectorIndex(payload)
