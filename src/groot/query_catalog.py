"""Validated CQ-01 through CQ-12 catalog and deterministic intent routing."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from types import MappingProxyType
from typing import Any, Mapping


QUERY_CATALOG_SCHEMA_VERSION = "groot-query-catalog/0.5.0"
_CQ_ID = re.compile(r"^CQ-(0[1-9]|1[0-2])$")
_EXPLICIT_CQ = re.compile(r"\bCQ[- ]?(0?[1-9]|1[0-2])\b", re.IGNORECASE)
_ALLOWED_HANDLERS = frozenset(
    {
        "canonical-identity",
        "affected-scope",
        "qualification-status",
        "active-plan",
        "plan-lineage",
        "aas-technical-provenance",
        "dependency-boundary",
        "counterfactual-result",
        "policy-rejection",
        "release-replay",
        "rd-change-risk",
        "unresolved-claims",
    }
)


@dataclass(frozen=True)
class QueryCatalogEntry:
    cq_id: str
    question_ko: str
    handler: str
    planes: tuple[str, ...]
    parameters: Mapping[str, Mapping[str, Any]]
    keywords: tuple[str, ...]
    evidence_artifacts: tuple[str, ...]


@dataclass(frozen=True)
class QueryCatalog:
    catalog_id: str
    entries: Mapping[str, QueryCatalogEntry]

    def get(self, cq_id: str) -> QueryCatalogEntry:
        try:
            return self.entries[cq_id.upper()]
        except KeyError as error:
            raise KeyError(f"unknown competency question: {cq_id}") from error

    def bind_parameters(
        self,
        cq_id: str,
        supplied: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        entry = self.get(cq_id)
        values = dict(supplied or {})
        unknown = set(values).difference(entry.parameters)
        if unknown:
            raise ValueError(f"unknown query parameters: {sorted(unknown)}")
        bound: dict[str, Any] = {}
        for name, contract in entry.parameters.items():
            value = values.get(name, contract["default"])
            if contract["type"] == "string" and not isinstance(value, str):
                raise ValueError(f"query parameter {name} must be a string")
            if value not in contract["allowed"]:
                raise ValueError(f"query parameter {name} is outside the allowed scope")
            bound[name] = value
        return bound

    def route(self, question: str) -> str:
        normalized = question.strip().lower()
        if not normalized:
            raise ValueError("natural-language query is required")
        explicit = _EXPLICIT_CQ.search(question)
        if explicit:
            return f"CQ-{int(explicit.group(1)):02d}"
        scores = {
            cq_id: sum(keyword.lower() in normalized for keyword in entry.keywords)
            for cq_id, entry in self.entries.items()
        }
        best_score = max(scores.values())
        winners = sorted(cq_id for cq_id, score in scores.items() if score == best_score)
        if best_score == 0:
            raise ValueError("query intent is outside the locked CQ-01 through CQ-12 catalog")
        if len(winners) != 1:
            raise ValueError(f"query intent is ambiguous across {', '.join(winners)}")
        return winners[0]


def load_query_catalog(
    project_root: Path,
    relative_path: str = "queries/v0.5.0/catalog.json",
) -> QueryCatalog:
    root = project_root.resolve()
    path = (root / relative_path).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("query catalog path is invalid")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schemaVersion") != QUERY_CATALOG_SCHEMA_VERSION:
        raise ValueError("unsupported query catalog schema")
    if payload.get("classification") != "synthetic-demo":
        raise ValueError("query catalog must be explicitly classified")
    entries: dict[str, QueryCatalogEntry] = {}
    for raw in payload.get("entries", []):
        cq_id = raw.get("cqId")
        if not isinstance(cq_id, str) or not _CQ_ID.fullmatch(cq_id):
            raise ValueError("query catalog CQ ID is invalid")
        if cq_id in entries:
            raise ValueError("query catalog CQ IDs must be unique")
        handler = raw.get("handler")
        if handler not in _ALLOWED_HANDLERS:
            raise ValueError("query catalog handler is not approved")
        planes = tuple(raw.get("planes", []))
        keywords = tuple(raw.get("keywords", []))
        evidence = tuple(raw.get("evidenceArtifacts", []))
        if not planes or not keywords or not evidence:
            raise ValueError("query catalog entries require planes, keywords, and evidence")
        parameters = raw.get("parameters")
        if not isinstance(parameters, dict) or not parameters:
            raise ValueError("query catalog entry requires bounded parameters")
        for contract in parameters.values():
            if contract.get("type") != "string":
                raise ValueError("only bounded string query parameters are supported")
            allowed = contract.get("allowed")
            if not isinstance(allowed, list) or not allowed:
                raise ValueError("query parameter requires an allowlist")
            if contract.get("default") not in allowed:
                raise ValueError("query parameter default must be allowlisted")
        entries[cq_id] = QueryCatalogEntry(
            cq_id,
            str(raw["questionKo"]),
            str(handler),
            planes,
            MappingProxyType(parameters),
            keywords,
            evidence,
        )
    expected = {f"CQ-{number:02d}" for number in range(1, 13)}
    if set(entries) != expected:
        raise ValueError("query catalog must define CQ-01 through CQ-12 exactly once")
    return QueryCatalog(str(payload["catalogId"]), MappingProxyType(entries))
