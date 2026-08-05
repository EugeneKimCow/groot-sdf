from __future__ import annotations

import unittest

from groot.query_safety import FixtureApproval, ScopeApproval, query_sha256


class QueryApprovalTests(unittest.TestCase):
    def test_approvals_are_bound_to_exact_query_bytes(self) -> None:
        query = 'match $material isa material, has rid "MAT-001";'
        digest = query_sha256(query)
        scope = ScopeApproval(digest, "material:MAT-001", True)
        fixture = FixtureApproval(digest, "v0.1-core", True)

        self.assertTrue(scope.approves(digest))
        self.assertTrue(fixture.approves(digest))

        modified_digest = query_sha256(query + "\n")
        self.assertFalse(scope.approves(modified_digest))
        self.assertFalse(fixture.approves(modified_digest))

    def test_rejected_external_checks_never_approve(self) -> None:
        digest = query_sha256("match $material isa material;")

        self.assertFalse(ScopeApproval(digest, "material:any", False).approves(digest))
        self.assertFalse(FixtureApproval(digest, "v0.1-core", False).approves(digest))

    def test_empty_query_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "must not be empty"):
            query_sha256("  \n")


if __name__ == "__main__":
    unittest.main()
