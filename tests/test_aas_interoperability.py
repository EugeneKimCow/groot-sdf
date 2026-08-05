from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from groot.aas import AasPackageValidator, AasValidationError
from groot.aas_mapping import AasMapper, ResolutionState
from tools.build_aasx_fixture import build


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA = PROJECT_ROOT / "aas/schema/aas-v3.2.0.json"
PACKAGE_DIR = PROJECT_ROOT / "aas/packages/v0.2.0"
MAPPING = PROJECT_ROOT / "aas/mappings/v0.2.0.json"


class AasInteroperabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.validator = AasPackageValidator(SCHEMA)
        cls.json_document = cls.validator.load_and_validate(
            PACKAGE_DIR / "supplier-cell-material.json"
        )
        cls.aasx_document = cls.validator.load_and_validate(
            PACKAGE_DIR / "supplier-cell-material.aasx"
        )
        cls.mapper = AasMapper(MAPPING)

    def test_vendored_normative_schema_matches_source_manifest(self) -> None:
        manifest = json.loads(
            (PROJECT_ROOT / "aas/schema/manifest.json").read_text(encoding="utf-8")
        )
        self.assertEqual(manifest["metamodelVersion"], "3.2.0")
        self.assertEqual(
            sha256(SCHEMA.read_bytes()).hexdigest(),
            manifest["files"][0]["sha256"],
        )

    def test_json_and_aasx_are_equivalent_valid_environments(self) -> None:
        self.assertEqual(self.json_document.environment, self.aasx_document.environment)
        self.assertEqual(
            self.json_document.environment_sha256,
            self.aasx_document.environment_sha256,
        )
        self.assertEqual(self.aasx_document.environment_member, "aasx/data.json")

    def test_package_manifest_locks_received_bytes(self) -> None:
        manifest = json.loads((PACKAGE_DIR / "manifest.json").read_text(encoding="utf-8"))
        for record in manifest["files"]:
            package = PACKAGE_DIR / record["path"]
            document = self.validator.load_and_validate(package)
            self.assertEqual(sha256(package.read_bytes()).hexdigest(), record["sha256"])
            self.assertEqual(document.environment_sha256, record["environmentSha256"])
        self.assertEqual(
            sha256(MAPPING.read_bytes()).hexdigest(),
            manifest["mappingSha256"],
        )

    def test_committed_aasx_rebuilds_byte_for_byte(self) -> None:
        with TemporaryDirectory() as directory:
            rebuilt = Path(directory) / "rebuilt.aasx"
            build(PACKAGE_DIR / "supplier-cell-material.json", rebuilt)
            self.assertEqual(
                rebuilt.read_bytes(),
                (PACKAGE_DIR / "supplier-cell-material.aasx").read_bytes(),
            )

    def test_metamodel_and_profile_fail_closed(self) -> None:
        invalid = deepcopy(self.json_document.environment)
        del invalid["assetAdministrationShells"][0]["assetInformation"]["assetKind"]
        with TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            path.write_text(json.dumps(invalid), encoding="utf-8")
            with self.assertRaisesRegex(AasValidationError, "metamodel validation failed"):
                self.validator.load_and_validate(path)

        invalid = deepcopy(self.json_document.environment)
        del invalid["submodels"][0]["submodelElements"][0]["value"][0]["value"][0][
            "semanticId"
        ]
        with TemporaryDirectory() as directory:
            path = Path(directory) / "invalid-profile.json"
            path.write_text(json.dumps(invalid), encoding="utf-8")
            with self.assertRaisesRegex(AasValidationError, "lacks semanticId"):
                self.validator.load_and_validate(path)

    def test_aasx_rejects_unsafe_member_paths(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "unsafe.aasx"
            with ZipFile(path, "w") as archive:
                archive.writestr("../outside.json", "{}")
            with self.assertRaisesRegex(AasValidationError, "unsafe AASX member path"):
                self.validator.load_and_validate(path)

    def test_mapping_keeps_unresolved_assertions_explicit(self) -> None:
        batch = self.mapper.map(self.aasx_document)
        states = {item.element_path: item.state for item in batch.assertions}
        self.assertEqual(
            states[
                "TechnicalPropertyAreas.CathodeMaterialProperties.SpecificCapacity"
            ],
            ResolutionState.APPROVED,
        )
        self.assertEqual(
            states[
                "TechnicalPropertyAreas.CathodeMaterialProperties.SupplierInternalGrade"
            ],
            ResolutionState.UNRESOLVED,
        )
        self.assertEqual(len(batch.governed_assertions), 1)

    def test_stale_or_unresolved_identity_never_approves_assertions(self) -> None:
        stale_environment = deepcopy(self.aasx_document.environment)
        stale_environment["submodels"][0]["administration"]["updatedAt"] = (
            "2025-01-01T00:00:00Z"
        )
        stale = self.mapper.map(replace(self.aasx_document, environment=stale_environment))
        self.assertEqual(stale.governed_assertions, ())
        self.assertTrue(all(item.state is ResolutionState.STALE for item in stale.assertions))

        unresolved_environment = deepcopy(self.aasx_document.environment)
        unresolved_environment["assetAdministrationShells"][0]["assetInformation"][
            "globalAssetId"
        ] = "urn:unknown:asset"
        unresolved = self.mapper.map(
            replace(self.aasx_document, environment=unresolved_environment)
        )
        self.assertIsNone(unresolved.identity)
        self.assertEqual(unresolved.governed_assertions, ())


if __name__ == "__main__":
    unittest.main()
