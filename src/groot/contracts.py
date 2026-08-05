"""Small, dependency-free trust contracts for the first GROOT milestone.

These contracts deliberately live outside the LLM runtime. They represent controls
that a model cannot waive through prompting or tool selection.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
import re


_SHA256 = re.compile(r"^[0-9a-f]{64}$")


class NormStatus(StrEnum):
    DRAFT = "draft"
    VALIDATED = "validated"
    APPROVED = "approved"
    ACTIVE = "active"
    RETIRED = "retired"


class DecisionStatus(StrEnum):
    PROPOSED = "proposed"
    APPROVAL_REQUIRED = "approval-required"
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass(frozen=True)
class EvidenceReference:
    source_kind: str
    locator: str
    snapshot_sha256: str

    def __post_init__(self) -> None:
        if not self.source_kind.strip():
            raise ValueError("evidence source_kind is required")
        if not self.locator.strip():
            raise ValueError("evidence locator is required")
        if not _SHA256.fullmatch(self.snapshot_sha256):
            raise ValueError("snapshot_sha256 must be a lowercase SHA-256 digest")


@dataclass(frozen=True)
class NormRecord:
    norm_id: str
    version: str
    status: NormStatus = NormStatus.DRAFT
    signature: str | None = None

    def __post_init__(self) -> None:
        if not self.norm_id.strip() or not self.version.strip():
            raise ValueError("norm_id and version are required")
        if self.status is NormStatus.ACTIVE and not (self.signature or "").strip():
            raise ValueError("an active norm must be signed")

    def approve(self) -> "NormRecord":
        if self.status not in {NormStatus.VALIDATED, NormStatus.APPROVED}:
            raise ValueError("only a validated norm can be approved")
        return replace(self, status=NormStatus.APPROVED)

    def activate(self, signature: str) -> "NormRecord":
        if self.status is not NormStatus.APPROVED:
            raise ValueError("only an approved norm can be activated")
        if not signature.strip():
            raise ValueError("activation requires a non-empty signature")
        return replace(self, status=NormStatus.ACTIVE, signature=signature)


@dataclass(frozen=True)
class GeneratedQueryGate:
    parsed: bool
    schema_checked: bool
    read_only: bool
    scope_checked: bool
    fixture_checked: bool

    @property
    def safe_for_activation(self) -> bool:
        return all(
            (
                self.parsed,
                self.schema_checked,
                self.read_only,
                self.scope_checked,
                self.fixture_checked,
            )
        )


@dataclass(frozen=True)
class DecisionEnvelope:
    decision_id: str
    status: DecisionStatus
    as_of: datetime
    evidence: tuple[EvidenceReference, ...] = ()

    def __post_init__(self) -> None:
        if not self.decision_id.strip():
            raise ValueError("decision_id is required")
        if self.as_of.tzinfo is None or self.as_of.utcoffset() is None:
            raise ValueError("as_of must be timezone-aware")
        if self.status in {DecisionStatus.APPROVED, DecisionStatus.REJECTED} and not self.evidence:
            raise ValueError("a concluded decision must carry evidence")
