from pathlib import Path
import tomllib
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class ScaffoldContractTests(unittest.TestCase):
    def test_required_governance_documents_exist(self) -> None:
        required = (
            "GROOT_MANIFESTO.md",
            "PROJECT_CHARTER.md",
            "docs/ontology/ONTOLOGY_REQUIREMENTS.md",
            "docs/ontology/COMPETENCY_QUESTIONS.md",
            "docs/ontology/TRUST_AND_AUTHORITY_MODEL.md",
            "docs/adr/ADR-001-storage-authority.md",
            "docs/adr/ADR-002-query-and-activation-gates.md",
            "docs/adr/ADR-003-aas-interoperability-boundary.md",
            "docs/releases/v0.1.0.md",
            "docs/releases/v0.2.0.md",
            "docs/aas/INTEROPERABILITY_PROFILE.md",
        )
        missing = [path for path in required if not (PROJECT_ROOT / path).is_file()]
        self.assertEqual(missing, [])

    def test_package_version_matches_v0_2_release(self) -> None:
        pyproject = tomllib.loads(
            (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        )
        self.assertEqual(pyproject["project"]["version"], "0.2.0")

    def test_schema_encodes_required_initial_patterns(self) -> None:
        schema = "\n".join(
            path.read_text(encoding="utf-8")
            for path in sorted((PROJECT_ROOT / "typedb" / "schema").glob("*.tql"))
        )
        for pattern in (
            "relation supply-qualification",
            "relation external-identity",
            "relation norm-signature",
            "relation decision-evidence",
            "relation aas-package-content",
            "relation grounded-technical-assertion",
            "fun plan-successors",
        ):
            self.assertIn(pattern, schema)

    def test_schema_does_not_model_high_volume_measurements(self) -> None:
        schema = "\n".join(
            path.read_text(encoding="utf-8")
            for path in sorted((PROJECT_ROOT / "typedb" / "schema").glob("*.tql"))
        )
        self.assertNotIn("entity measurement", schema)
        self.assertNotIn("entity sensor-reading", schema)


if __name__ == "__main__":
    unittest.main()
