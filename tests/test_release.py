from __future__ import annotations

from pathlib import Path
import unittest

from groot.release import load_release_manifest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_V0_3_RELEASE_SHA256 = (
    "5e44eba821a7d4dd594a7ed2c93713142053853e83a9583c8b3b4d4a67657d57"
)
EXPECTED_V0_4_RELEASE_SHA256 = (
    "c68afc18093b6d356f3586c410d640a20dcc733f9f6404ab67a17e4352800d82"
)
EXPECTED_V0_5_RELEASE_SHA256 = (
    "32472cdcbf7f395dc85fa894ae183903d6581290b377e94a0f7574a8d0a03452"
)


class ReleaseManifestTests(unittest.TestCase):
    def test_v0_3_release_artifacts_are_digest_verified(self) -> None:
        release = load_release_manifest(
            PROJECT_ROOT, "releases/v0.3.0/manifest.json"
        )
        self.assertEqual(release.release, "v0.3.0")
        self.assertEqual(release.digest, EXPECTED_V0_3_RELEASE_SHA256)
        self.assertEqual(release.payload["gates"]["localModel"], "passed-4-of-4")
        self.assertEqual(
            release.payload["gates"]["authorityBoundary"], "approval-required"
        )

    def test_v0_4_release_chains_to_v0_3_and_keeps_causality_unresolved(self) -> None:
        release = load_release_manifest(
            PROJECT_ROOT, "releases/v0.4.0/manifest.json"
        )
        self.assertEqual(release.release, "v0.4.0")
        self.assertEqual(release.digest, EXPECTED_V0_4_RELEASE_SHA256)
        self.assertEqual(release.payload["gates"]["cq11Replay"], "passed")
        self.assertEqual(
            release.payload["gates"]["crossDesignCausality"], "unresolved"
        )
        parent = next(
            item
            for item in release.payload["artifacts"]
            if item["role"] == "parent-release-manifest"
        )
        self.assertEqual(parent["path"], "releases/v0.3.0/manifest.json")

    def test_v0_5_release_chains_to_v0_4_and_prohibits_raw_queries(self) -> None:
        release = load_release_manifest(
            PROJECT_ROOT, "releases/v0.5.0/manifest.json"
        )
        self.assertEqual(release.release, "v0.5.0")
        self.assertEqual(release.digest, EXPECTED_V0_5_RELEASE_SHA256)
        self.assertEqual(release.payload["gates"]["queryCatalog"], "passed-12-of-12")
        self.assertEqual(release.payload["gates"]["rawQueryInput"], "prohibited")
        self.assertEqual(
            release.payload["gates"]["authorityBoundary"],
            "no-autonomous-execution",
        )


if __name__ == "__main__":
    unittest.main()
