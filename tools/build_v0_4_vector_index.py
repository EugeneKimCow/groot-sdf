#!/usr/bin/env python3
"""Print the deterministic v0.4 sparse document-vector projection."""

from pathlib import Path

from groot.retrieval import build_document_index


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LEGACY_ROOT = PROJECT_ROOT / "sources/raw/legacy/git-lges-2026"


if __name__ == "__main__":
    print(build_document_index(LEGACY_ROOT).canonical_json(), end="")
