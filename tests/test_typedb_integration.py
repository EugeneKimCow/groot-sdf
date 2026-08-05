"""Opt-in integration tests against the pinned local TypeDB service."""

from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import unittest
from uuid import uuid4

from typedb.common.exception import TypeDBDriverException
from typedb.driver import Credentials, DriverOptions, DriverTlsConfig, TypeDB
from typedb.driver import TransactionType

from groot.contracts import NormRecord, NormStatus
from groot.aas import AasPackageValidator
from groot.aas_mapping import AasMapper
from groot.query_safety import (
    FixtureApproval,
    ScopeApproval,
    TypeDBQuerySafetyValidator,
    query_sha256,
)
from groot.typedb_norms import NormActivationRepository
from groot.typedb_aas import AasTypeDBRepository
from groot.scenario import load_locked_scenario
from groot.typedb_rca import SopTypeDBRepository
from groot.rd import load_rd_scenario
from groot.typedb_rd import RdTypeDBRepository
from groot.demo import load_demo_dataset
from groot.typedb_demo import DemoTypeDBRepository


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = PROJECT_ROOT / "tests" / "fixtures" / "typedb"
SCHEMA_DIR = PROJECT_ROOT / "typedb" / "schema"
RUN_INTEGRATION = os.environ.get("GROOT_RUN_TYPEDB_INTEGRATION") == "1"


@unittest.skipUnless(
    RUN_INTEGRATION,
    "set GROOT_RUN_TYPEDB_INTEGRATION=1 to run TypeDB integration tests",
)
class TypeDBSchemaIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.database = f"groot_it_{uuid4().hex}"
        address = os.environ.get("TYPEDB_ADDRESS", "localhost:1729")
        cls.driver = TypeDB.driver(
            address,
            Credentials(
                os.environ.get("TYPEDB_USERNAME", "admin"),
                os.environ.get("TYPEDB_PASSWORD", "password"),
            ),
            DriverOptions(DriverTlsConfig.disabled()),
        )
        cls.addClassCleanup(cls._clean_database)

        cls.load_result = subprocess.run(
            [
                sys.executable,
                str(PROJECT_ROOT / "tools" / "load_schema.py"),
                "--db",
                cls.database,
                "--recreate",
            ],
            cwd=PROJECT_ROOT,
            env=os.environ.copy(),
            check=False,
            capture_output=True,
            text=True,
        )
        if cls.load_result.returncode != 0:
            raise AssertionError(cls.load_result.stderr)

        tx = cls.driver.transaction(cls.database, TransactionType.WRITE)
        try:
            answer = tx.query(cls._fixture("v0_1_valid.tql")).resolve()
            list(answer.as_concept_rows())
            tx.commit()
        finally:
            if tx.is_open():
                tx.close()

        document = AasPackageValidator(
            PROJECT_ROOT / "aas/schema/aas-v3.2.0.json"
        ).load_and_validate(
            PROJECT_ROOT / "aas/packages/v0.2.0/supplier-cell-material.aasx"
        )
        cls.aas_batch = AasMapper(
            PROJECT_ROOT / "aas/mappings/v0.2.0.json"
        ).map(document)
        AasTypeDBRepository(cls.driver, cls.database).ingest(cls.aas_batch)

    @classmethod
    def _clean_database(cls) -> None:
        if cls.driver.databases.contains(cls.database):
            cls.driver.databases.get(cls.database).delete()
        cls.driver.close()

    @staticmethod
    def _fixture(name: str) -> str:
        return (FIXTURE_DIR / name).read_text(encoding="utf-8")

    def _query_values(self, query: str, *columns: str) -> list[tuple[object, ...]]:
        tx = self.driver.transaction(self.database, TransactionType.READ)
        try:
            rows = list(tx.query(query).resolve().as_concept_rows())
            return [
                tuple(row.get(column).as_attribute().get_value() for column in columns)
                for row in rows
            ]
        finally:
            tx.close()

    def _assert_fixture_rejected(self, name: str) -> None:
        tx = self.driver.transaction(self.database, TransactionType.WRITE)
        try:
            with self.assertRaises(TypeDBDriverException):
                answer = tx.query(self._fixture(name)).resolve()
                list(answer.as_concept_rows())
                tx.commit()
        finally:
            if tx.is_open():
                tx.close()

    def _write(self, query: str) -> None:
        tx = self.driver.transaction(self.database, TransactionType.WRITE)
        try:
            answer = tx.query(query).resolve()
            list(answer.as_concept_rows())
            tx.commit()
        finally:
            if tx.is_open():
                tx.close()

    def test_schema_loader_commits_all_modules_to_a_fresh_database(self) -> None:
        module_count = len(list(SCHEMA_DIR.glob("*.tql")))
        self.assertTrue(self.driver.databases.contains(self.database))
        self.assertIn(f"loaded {module_count} schema modules", self.load_result.stdout)

    def test_canonical_identity_retains_mapping_provenance(self) -> None:
        rows = self._query_values(
            """
            match
              $material isa material, has rid "MAT-001";
              $identity isa external-identity,
                links (canonical: $material, external: $external),
                has mapping-version $mapping_version,
                has source-ref $source_ref;
              $external has external-id $external_id;
            select $external_id, $mapping_version, $source_ref;
            """,
            "external_id",
            "mapping_version",
            "source_ref",
        )
        self.assertEqual(
            rows,
            [("100001", "map-v1", "mapping:material-map-v1")],
        )

    def test_qualification_is_scoped_and_time_bounded(self) -> None:
        query = """
            match
              $qualification isa supply-qualification,
                links (
                  qualified-supplier: $supplier,
                  qualified-material: $material,
                  qualified-plant: $plant,
                  qualified-product: $product,
                  qualification-approval: $approval
                ),
                has valid-from $valid_from,
                has valid-to $valid_to;
              $valid_from <= AS_OF;
              $valid_to >= AS_OF;
              $supplier has rid $supplier_rid;
              $material has rid $material_rid;
              $plant has rid $plant_rid;
              $product has rid $product_rid;
              $approval has rid $approval_rid;
            select $supplier_rid, $material_rid, $plant_rid, $product_rid, $approval_rid;
        """
        columns = (
            "supplier_rid",
            "material_rid",
            "plant_rid",
            "product_rid",
            "approval_rid",
        )

        in_range = self._query_values(
            query.replace("AS_OF", "2026-06-01T00:00:00"),
            *columns,
        )
        out_of_range = self._query_values(
            query.replace("AS_OF", "2027-06-01T00:00:00"),
            *columns,
        )

        self.assertEqual(
            in_range,
            [("SUP-001", "MAT-001", "PLANT-001", "PROD-001", "APR-001")],
        )
        self.assertEqual(out_of_range, [])

    def test_recursive_plan_lineage_returns_all_successors(self) -> None:
        rows = self._query_values(
            """
            match
              $root isa plan, has rid "PLAN-001";
              let $successor in plan-successors($root);
              $successor has rid $successor_rid;
            select $successor_rid;
            """,
            "successor_rid",
        )
        self.assertEqual({rid for (rid,) in rows}, {"PLAN-002", "PLAN-003"})

    def test_v0_2_aas_grounding_preserves_provenance_and_resolution(self) -> None:
        batch = self.aas_batch

        identities = self._query_values(
            """
            match
              $material isa material, has rid "MAT-NCM811-G2";
              $identity isa external-identity,
                links (canonical: $material, external: $external),
                has mapping-version $mapping_version;
              $external has source-system $source_system, has external-id $external_id;
            select $source_system, $external_id, $mapping_version;
            """,
            "source_system",
            "external_id",
            "mapping_version",
        )
        self.assertEqual(
            {(system, external_id) for system, external_id, _ in identities},
            {
                ("aas", "urn:groot:asset:material:ncm811-g2"),
                ("document", "DOC-2026-0052R:HB-N81C"),
                ("erp", "ITM-100341"),
                ("plm", "MDS-MAT-0001"),
                ("qms", "SPEC-DCIR-02"),
            },
        )
        self.assertEqual(
            {version for _, _, version in identities},
            {"groot-aas-mapping/0.2.0"},
        )

        grounded = self._query_values(
            """
            match
              $package isa aas-package,
                has content-sha256 $package_sha256,
                has mapping-version $mapping_version;
              $package_link isa aas-package-content,
                links (source-package: $package, contained-submodel: $submodel);
              $submodel isa aas-submodel,
                has external-id $submodel_id,
                has semantic-id $submodel_semantic_id;
              $submodel_link isa aas-submodel-assertion,
                links (assertion-submodel: $submodel, contained-assertion: $assertion);
              $assertion isa aas-assertion,
                has status "approved",
                has semantic-id $property_semantic_id,
                has property-value $value;
              $grounding isa grounded-technical-assertion,
                links (source-assertion: $assertion, grounded-material: $material);
              $material has rid "MAT-NCM811-G2";
            select $package_sha256, $mapping_version, $submodel_id,
                   $submodel_semantic_id, $property_semantic_id, $value;
            """,
            "package_sha256",
            "mapping_version",
            "submodel_id",
            "submodel_semantic_id",
            "property_semantic_id",
            "value",
        )
        self.assertEqual(
            grounded,
            [
                (
                    batch.package_sha256,
                    "groot-aas-mapping/0.2.0",
                    "urn:groot:submodel:technical-data:ncm811-g2",
                    "0173-1#01-AHX837#002",
                    "urn:groot:semantic:material:specific-capacity",
                    "205",
                )
            ],
        )

        unresolved = self._query_values(
            """
            match
              $assertion isa aas-assertion,
                has status "unresolved",
                has rid $assertion_rid;
            select $assertion_rid;
            """,
            "assertion_rid",
        )
        grounded_ids = self._query_values(
            """
            match
              $grounding isa grounded-technical-assertion,
                links (source-assertion: $assertion);
              $assertion has rid $assertion_rid;
            select $assertion_rid;
            """,
            "assertion_rid",
        )
        self.assertEqual(len(unresolved), 1)
        self.assertTrue(set(unresolved).isdisjoint(grounded_ids))

    def test_v0_3_rca_scope_lineage_evidence_and_counterfactual_are_queryable(self) -> None:
        package = load_locked_scenario(PROJECT_ROOT)
        manifest = PROJECT_ROOT / "scenarios/v0.3.0/manifest.json"
        SopTypeDBRepository(self.driver, self.database).ingest(
            package,
            scenario_manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),
            ledger_fingerprint="d" * 64,
        )

        scope = self._query_values(
            """
            match
              $deviation isa deviation, has rid "DEV-OTIF-2026-W29-001";
              $scope isa deviation-scope,
                links (
                  scoped-deviation: $deviation,
                  affected-product: $product,
                  affected-plant: $plant,
                  affected-customer: $customer
                ),
                has period-code $period;
              $product has rid $product_id;
              $plant has rid $plant_id;
              $customer has rid $customer_id;
            select $product_id, $plant_id, $customer_id, $period;
            """,
            "product_id",
            "plant_id",
            "customer_id",
            "period",
        )
        self.assertEqual(
            scope,
            [
                (
                    "FG-PCV-N78-12S",
                    "PLANT-OCHANG-PILOT",
                    "CUSTOMER-AURORA-CV",
                    "2026-W29",
                )
            ],
        )

        descendants = self._query_values(
            """
            match
              $root isa plan, has rid "SOP-PLAN-2026-W29-v1";
              let $successor in plan-successors($root);
              $successor has rid $successor_id;
            select $successor_id;
            """,
            "successor_id",
        )
        self.assertEqual(descendants, [("SOP-PLAN-2026-W29-v2",)])

        reviewed_root = self._query_values(
            """
            match
              $assessment isa causal-assessment,
                links (
                  assessed-deviation: $deviation,
                  assessed-hypothesis: $hypothesis,
                  tested-counterfactual: $counterfactual
                ),
                has classification "root",
                has status "supported";
              $deviation has rid $deviation_id;
              $hypothesis has rid $claim_id;
              $counterfactual has rid $test_id;
            select $deviation_id, $claim_id, $test_id;
            """,
            "deviation_id",
            "claim_id",
            "test_id",
        )
        self.assertEqual(
            reviewed_root,
            [
                (
                    "DEV-OTIF-2026-W29-001",
                    "CAUSE-SUP01-DELAY",
                    "CF-REMOVE-SUP01-DELAY",
                )
            ],
        )

        root_evidence = self._query_values(
            """
            match
              $hypothesis isa causal-hypothesis,
                has rid "CAUSE-SUP01-DELAY";
              $link isa hypothesis-evidence,
                links (
                  evidenced-hypothesis: $hypothesis,
                  cited-evidence: $evidence
                ),
                has role-name "supporting";
              $evidence has rid $evidence_id, has evidence-kind $kind;
            select $evidence_id, $kind;
            """,
            "evidence_id",
            "kind",
        )
        self.assertEqual(len(root_evidence), 3)
        self.assertNotIn("graph-dependency", {kind for _, kind in root_evidence})

        unresolved = self._query_values(
            """
            match
              $hypothesis isa causal-hypothesis,
                has status "refuted",
                has rid $claim_id;
            select $claim_id;
            """,
            "claim_id",
        )
        self.assertEqual(
            {claim_id for (claim_id,) in unresolved},
            {"CAUSE-PLANT-CAPACITY", "CAUSE-DEMAND-SPIKE"},
        )

    def test_active_norm_authorization_requires_signature_evidence(self) -> None:
        rows = self._query_values(
            """
            match
              $norm isa norm, has status "active", has rid $norm_rid;
              $signature isa norm-signature,
                links (signed-norm: $norm, signer: $authority),
                has signature-value $signature_value,
                has signed-at $signed_at;
              $authority has rid $authority_rid;
            select $norm_rid, $authority_rid, $signature_value;
            """,
            "norm_rid",
            "authority_rid",
            "signature_value",
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0], ("NORM-SCM-001", "AUTH-001", "ed25519:test-signature"))

    def test_v0_4_cq_11_condition_match_is_queryable_but_non_causal(self) -> None:
        package = load_rd_scenario(PROJECT_ROOT)
        RdTypeDBRepository(self.driver, self.database).ingest(package)

        risks = self._query_values(
            """
            match
              $change isa engineering-change, has rid "PLN-2026-014";
              $material_link isa change-material,
                links (proposed-change: $change, proposed-material: $material);
              $material has rid $material_id;
              $risk isa change-risk,
                links (assessed-change: $change, matched-condition: $condition),
                has classification $classification,
                has status $transfer_status,
                has causal-conclusion $causal;
              $condition has rid $condition_id;
            select $material_id, $condition_id, $classification,
                   $transfer_status, $causal;
            """,
            "material_id",
            "condition_id",
            "classification",
            "transfer_status",
            "causal",
        )
        self.assertEqual(len(risks), 3)
        self.assertEqual({row[0] for row in risks}, {"MDS-MAT-0007"})
        self.assertEqual(
            {row[1] for row in risks},
            {
                "COND-BINDER-PVDF-H2",
                "COND-PROCESS-SOLVENT-NMP",
                "COND-HIGH-TEMPERATURE-STORAGE-TEST",
            },
        )
        self.assertEqual({row[2] for row in risks}, {"historical-condition-match"})
        self.assertEqual({row[3] for row in risks}, {"unresolved-cross-design"})
        self.assertEqual({row[4] for row in risks}, {False})

        decisions = self._query_values(
            """
            match
              $link isa change-decision,
                links (governed-change: $change, risk-decision: $decision);
              $change has rid "PLN-2026-014";
              $decision has status $status;
              $evidence_link isa decision-evidence,
                links (evidenced-decision: $decision, supporting-evidence: $evidence);
              $evidence has rid $evidence_id;
            select $status, $evidence_id;
            """,
            "status",
            "evidence_id",
        )
        self.assertEqual(len(decisions), 7)
        self.assertEqual({status for status, _ in decisions}, {"approval-required"})

    def test_v0_5_demo_adds_unreviewed_scope_and_lineage_without_causality(self) -> None:
        dataset = load_demo_dataset(PROJECT_ROOT)
        manifest = PROJECT_ROOT / "demo/v0.5.0/manifest.json"
        DemoTypeDBRepository(self.driver, self.database).ingest(
            dataset,
            manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),
        )
        deviations = self._query_values(
            """
            match
              $deviation isa deviation,
                has status "unreviewed",
                has rid $deviation_id;
              $scope isa deviation-scope,
                links (scoped-deviation: $deviation),
                has period-code $period;
            select $deviation_id, $period;
            """,
            "deviation_id",
            "period",
        )
        self.assertEqual(
            set(deviations),
            {
                ("DEV-SOP-DEMO-2026-W31-DOWNTIME", "2026-W31"),
                ("DEV-SOP-DEMO-2026-W32-DEMAND-REVISION", "2026-W32"),
            },
        )
        lineage = self._query_values(
            """
            match
              $root isa plan, has rid "DEMO-PLAN-DEMAND-v1";
              let $successor in plan-successors($root);
              $successor has rid $successor_id;
            select $successor_id;
            """,
            "successor_id",
        )
        self.assertEqual(lineage, [("DEMO-PLAN-DEMAND-v2",)])
        causal = self._query_values(
            """
            match
              $change isa engineering-change,
                has rid "PLN-DEMO-2026-015";
              $risk isa change-risk, links (assessed-change: $change);
            select $risk;
            """,
            "risk",
        )
        self.assertEqual(causal, [])

    def test_generated_read_query_requires_all_bound_gates(self) -> None:
        query = 'match $material isa material, has rid "MAT-001";'
        digest = query_sha256(query)
        scope = ScopeApproval(digest, "material:MAT-001", True)
        fixture = FixtureApproval(digest, "v0.1-core", True)

        tx = self.driver.transaction(self.database, TransactionType.READ)
        try:
            assessment = TypeDBQuerySafetyValidator.assess(
                tx,
                query,
                scope,
                fixture,
            )
        finally:
            tx.close()

        self.assertTrue(assessment.safe_for_activation)
        self.assertEqual(assessment.rejection_reasons, ())

    def test_generated_write_query_is_rejected_without_execution(self) -> None:
        query = "insert $material isa material;"
        digest = query_sha256(query)
        tx = self.driver.transaction(self.database, TransactionType.READ)
        try:
            assessment = TypeDBQuerySafetyValidator.assess(
                tx,
                query,
                ScopeApproval(digest, "material:any", True),
                FixtureApproval(digest, "v0.1-core", True),
            )
        finally:
            tx.close()

        self.assertTrue(assessment.gate.parsed)
        self.assertTrue(assessment.gate.schema_checked)
        self.assertFalse(assessment.gate.read_only)
        self.assertFalse(assessment.safe_for_activation)
        self.assertIn("query-is-not-read-only", assessment.rejection_reasons)

    def test_generated_schema_query_is_rejected_without_execution(self) -> None:
        query = "define entity generated-enterprise-type;"
        digest = query_sha256(query)
        tx = self.driver.transaction(self.database, TransactionType.READ)
        try:
            assessment = TypeDBQuerySafetyValidator.assess(
                tx,
                query,
                ScopeApproval(digest, "schema:none", True),
                FixtureApproval(digest, "v0.1-core", True),
            )
        finally:
            tx.close()

        self.assertFalse(assessment.safe_for_activation)

    def test_generated_query_with_unknown_schema_type_is_rejected(self) -> None:
        query = "match $thing isa unknown-enterprise-type;"
        digest = query_sha256(query)
        tx = self.driver.transaction(self.database, TransactionType.READ)
        try:
            assessment = TypeDBQuerySafetyValidator.assess(
                tx,
                query,
                ScopeApproval(digest, "test:unknown", True),
                FixtureApproval(digest, "v0.1-core", True),
            )
        finally:
            tx.close()

        self.assertFalse(assessment.gate.parsed)
        self.assertFalse(assessment.gate.schema_checked)
        self.assertFalse(assessment.safe_for_activation)

    def test_norm_repository_activates_only_signed_approved_norm(self) -> None:
        self._write(
            """
            insert
              $norm isa norm,
                has rid "NORM-SCM-002",
                has version-code "1.0.0",
                has status "approved",
                has valid-from 2026-01-01T00:00:00,
                has valid-to 2026-12-31T23:59:59;
            """
        )
        approved = NormRecord(
            "NORM-SCM-002",
            "1.0.0",
            NormStatus.VALIDATED,
        ).approve()
        repository = NormActivationRepository(self.driver, self.database)

        with self.assertRaisesRegex(ValueError, "non-empty signature"):
            repository.activate(
                approved,
                "AUTH-001",
                "",
                datetime(2026, 8, 5, tzinfo=UTC),
            )

        active = repository.activate(
            approved,
            "AUTH-001",
            "ed25519:repository-signature",
            datetime(2026, 8, 5, tzinfo=UTC),
        )
        rows = self._query_values(
            """
            match
              $norm isa norm,
                has rid "NORM-SCM-002",
                has status $status;
              norm-signature(
                signed-norm: $norm,
                signer: $authority
              ) has signature-value $signature;
            select $status, $signature;
            """,
            "status",
            "signature",
        )

        self.assertEqual(active.status, NormStatus.ACTIVE)
        self.assertEqual(rows, [("active", "ed25519:repository-signature")])

        with self.assertRaisesRegex(LookupError, "must both exist"):
            repository.activate(
                approved,
                "AUTH-001",
                "ed25519:second-signature",
                datetime(2026, 8, 5, tzinfo=UTC),
            )

    def test_invalid_role_player_is_rejected(self) -> None:
        self._assert_fixture_rejected("v0_1_invalid_role_player.tql")

    def test_incomplete_identity_is_rejected(self) -> None:
        self._assert_fixture_rejected("v0_1_incomplete_identity.tql")

    def test_incomplete_qualification_is_rejected(self) -> None:
        self._assert_fixture_rejected("v0_1_incomplete_qualification.tql")

    def test_incomplete_norm_signature_is_rejected(self) -> None:
        self._assert_fixture_rejected("v0_1_incomplete_norm_signature.tql")

    def test_invalid_lineage_role_is_rejected(self) -> None:
        self._assert_fixture_rejected("v0_1_invalid_lineage_role.tql")

    def test_duplicate_domain_key_is_rejected(self) -> None:
        self._assert_fixture_rejected("v0_1_duplicate_key.tql")


if __name__ == "__main__":
    unittest.main()
