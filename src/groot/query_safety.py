"""Deterministic gates for TypeQL generated outside the trusted codebase."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re

from typedb.common.exception import TypeDBDriverException

from groot.contracts import GeneratedQueryGate


_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def query_sha256(query: str) -> str:
    if not query.strip():
        raise ValueError("query must not be empty")
    return hashlib.sha256(query.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ScopeApproval:
    """An external authority's decision bound to the exact query bytes."""

    query_sha256: str
    scope_id: str
    approved: bool

    def __post_init__(self) -> None:
        if not _SHA256.fullmatch(self.query_sha256):
            raise ValueError("query_sha256 must be a lowercase SHA-256 digest")
        if not self.scope_id.strip():
            raise ValueError("scope_id is required")

    def approves(self, digest: str) -> bool:
        return self.approved and self.query_sha256 == digest


@dataclass(frozen=True)
class FixtureApproval:
    """A fixture execution result bound to the exact query bytes."""

    query_sha256: str
    fixture_set: str
    passed: bool

    def __post_init__(self) -> None:
        if not _SHA256.fullmatch(self.query_sha256):
            raise ValueError("query_sha256 must be a lowercase SHA-256 digest")
        if not self.fixture_set.strip():
            raise ValueError("fixture_set is required")

    def approves(self, digest: str) -> bool:
        return self.passed and self.query_sha256 == digest


@dataclass(frozen=True)
class QuerySafetyAssessment:
    query_sha256: str
    gate: GeneratedQueryGate
    rejection_reasons: tuple[str, ...]

    @property
    def safe_for_activation(self) -> bool:
        return self.gate.safe_for_activation


class TypeDBQuerySafetyValidator:
    """Analyze TypeQL without executing it and bind independent approvals."""

    @staticmethod
    def assess(
        transaction,
        query: str,
        scope: ScopeApproval,
        fixture: FixtureApproval,
    ) -> QuerySafetyAssessment:
        digest = query_sha256(query)
        scope_checked = scope.approves(digest)
        fixture_checked = fixture.approves(digest)

        try:
            analyzed = transaction.analyze(query).resolve()
            stages = tuple(analyzed.pipeline().stages())
        except TypeDBDriverException:
            gate = GeneratedQueryGate(
                parsed=False,
                schema_checked=False,
                read_only=False,
                scope_checked=scope_checked,
                fixture_checked=fixture_checked,
            )
            return QuerySafetyAssessment(
                digest,
                gate,
                ("parse-or-schema-check-failed",),
            )

        read_only = not any(
            stage.is_insert()
            or stage.is_put()
            or stage.is_update()
            or stage.is_delete()
            for stage in stages
        )
        gate = GeneratedQueryGate(
            parsed=True,
            schema_checked=True,
            read_only=read_only,
            scope_checked=scope_checked,
            fixture_checked=fixture_checked,
        )
        reasons: list[str] = []
        if not read_only:
            reasons.append("query-is-not-read-only")
        if not scope_checked:
            reasons.append("scope-approval-missing-or-stale")
        if not fixture_checked:
            reasons.append("fixture-approval-missing-or-stale")
        return QuerySafetyAssessment(digest, gate, tuple(reasons))
