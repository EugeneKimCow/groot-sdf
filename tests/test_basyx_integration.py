from __future__ import annotations

import os
from pathlib import Path
import unittest

from groot.aas import AasPackageValidator, BaSyxAasRepositoryClient, reference_value


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUN_INTEGRATION = os.environ.get("GROOT_RUN_BASYX_INTEGRATION") == "1"


@unittest.skipUnless(
    RUN_INTEGRATION,
    "set GROOT_RUN_BASYX_INTEGRATION=1 to run BaSyx integration tests",
)
class BaSyxIntegrationTests(unittest.TestCase):
    def test_validated_environment_round_trips_through_repository(self) -> None:
        document = AasPackageValidator(
            PROJECT_ROOT / "aas/schema/aas-v3.2.0.json"
        ).load_and_validate(
            PROJECT_ROOT / "aas/packages/v0.2.0/supplier-cell-material.aasx"
        )
        client = BaSyxAasRepositoryClient(
            os.environ.get("BASYX_URL", "http://localhost:8081")
        )
        self.assertEqual(client.health()["status"], "UP")
        client.store_environment(document.environment)

        shell_id = document.environment["assetAdministrationShells"][0]["id"]
        submodel_id = document.environment["submodels"][0]["id"]
        stored_shell = client.get_shell(shell_id)
        stored_submodel = client.get_submodel(submodel_id)

        self.assertEqual(stored_shell["assetInformation"]["globalAssetId"],
                         "urn:groot:asset:material:ncm811-g2")
        self.assertEqual(stored_submodel["id"], submodel_id)
        self.assertEqual(
            reference_value(stored_submodel["semanticId"]),
            "0173-1#01-AHX837#002",
        )


if __name__ == "__main__":
    unittest.main()
