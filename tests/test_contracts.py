from datetime import UTC, datetime
from pathlib import Path
import sys
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from groot.contracts import (  # noqa: E402
    DecisionEnvelope,
    DecisionStatus,
    EvidenceReference,
    GeneratedQueryGate,
    NormRecord,
    NormStatus,
)


class NormContractTests(unittest.TestCase):
    def test_unsigned_active_norm_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "must be signed"):
            NormRecord("NORM-SCM-001", "1.0.0", NormStatus.ACTIVE)

    def test_activation_requires_approved_status_and_signature(self) -> None:
        validated = NormRecord("NORM-SCM-001", "1.0.0", NormStatus.VALIDATED)
        approved = validated.approve()

        with self.assertRaisesRegex(ValueError, "non-empty signature"):
            approved.activate("")

        active = approved.activate("ed25519:test-signature")
        self.assertEqual(active.status, NormStatus.ACTIVE)
        self.assertEqual(active.signature, "ed25519:test-signature")


class QueryGateTests(unittest.TestCase):
    def test_all_generated_query_gates_are_required(self) -> None:
        safe = GeneratedQueryGate(True, True, True, True, True)
        unsafe = GeneratedQueryGate(True, True, True, False, True)

        self.assertTrue(safe.safe_for_activation)
        self.assertFalse(unsafe.safe_for_activation)


class DecisionContractTests(unittest.TestCase):
    def test_concluded_decision_requires_evidence(self) -> None:
        with self.assertRaisesRegex(ValueError, "must carry evidence"):
            DecisionEnvelope(
                "DEC-001",
                DecisionStatus.APPROVED,
                datetime.now(UTC),
            )

    def test_decision_time_must_be_timezone_aware(self) -> None:
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            DecisionEnvelope(
                "DEC-001",
                DecisionStatus.PROPOSED,
                datetime(2026, 8, 4, 12, 0, 0),
            )

    def test_approved_decision_with_snapshot_evidence_is_valid(self) -> None:
        evidence = EvidenceReference("postgres", "scm.production_plan:42", "a" * 64)
        decision = DecisionEnvelope(
            "DEC-001",
            DecisionStatus.APPROVED,
            datetime.now(UTC),
            (evidence,),
        )
        self.assertEqual(decision.evidence[0].source_kind, "postgres")


if __name__ == "__main__":
    unittest.main()
