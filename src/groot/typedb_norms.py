"""The only trusted v0.1 write path for activating a stored norm."""

from __future__ import annotations

from datetime import UTC, datetime
import json

from typedb.driver import TransactionType

from groot.contracts import NormRecord


class NormActivationRepository:
    def __init__(self, driver, database: str) -> None:
        if not database.strip():
            raise ValueError("database is required")
        self._driver = driver
        self._database = database

    def activate(
        self,
        approved: NormRecord,
        authority_id: str,
        signature: str,
        signed_at: datetime,
    ) -> NormRecord:
        if not authority_id.strip():
            raise ValueError("authority_id is required")
        if signed_at.tzinfo is None or signed_at.utcoffset() is None:
            raise ValueError("signed_at must be timezone-aware")

        active = approved.activate(signature)
        signed_at_utc = (
            signed_at.astimezone(UTC)
            .replace(tzinfo=None)
            .isoformat(timespec="microseconds")
        )
        literal = lambda value: json.dumps(value, ensure_ascii=False)
        query = f"""
            match
              $norm isa norm,
                has rid {literal(approved.norm_id)},
                has version-code {literal(approved.version)},
                has status "approved";
              $authority isa authority, has rid {literal(authority_id)};
            update
              $norm has status "active";
            insert
              norm-signature(
                signed-norm: $norm,
                signer: $authority
              ) has signature-value {literal(active.signature)},
                has signed-at {signed_at_utc};
        """

        tx = self._driver.transaction(self._database, TransactionType.WRITE)
        try:
            answer = tx.query(query).resolve()
            rows = list(answer.as_concept_rows())
            if len(rows) != 1:
                tx.rollback()
                raise LookupError(
                    "approved norm version and signing authority must both exist"
                )
            tx.commit()
        finally:
            if tx.is_open():
                tx.close()

        return active
