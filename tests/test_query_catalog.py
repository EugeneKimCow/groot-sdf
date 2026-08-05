from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import unittest

from groot.query_catalog import load_query_catalog


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_CATALOG_SHA256 = (
    "4214e479a7906734f4ff600257313d3733a4e60132aed05a110b1a2e864e83c3"
)


class QueryCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = load_query_catalog(PROJECT_ROOT)

    def test_catalog_contains_every_competency_question_once(self) -> None:
        catalog_path = PROJECT_ROOT / "queries/v0.5.0/catalog.json"
        self.assertEqual(
            sha256(catalog_path.read_bytes()).hexdigest(), EXPECTED_CATALOG_SHA256
        )
        self.assertEqual(
            set(self.catalog.entries),
            {f"CQ-{number:02d}" for number in range(1, 13)},
        )
        self.assertTrue(all(entry.planes for entry in self.catalog.entries.values()))
        self.assertTrue(
            all(entry.evidence_artifacts for entry in self.catalog.entries.values())
        )

    def test_parameters_are_defaulted_and_allowlisted(self) -> None:
        self.assertEqual(
            self.catalog.bind_parameters("CQ-05"),
            {"planId": "SOP-PLAN-2026-W29-v1"},
        )
        self.assertEqual(
            self.catalog.bind_parameters(
                "CQ-05", {"planId": "DEMO-PLAN-DEMAND-v1"}
            ),
            {"planId": "DEMO-PLAN-DEMAND-v1"},
        )
        with self.assertRaisesRegex(ValueError, "outside the allowed scope"):
            self.catalog.bind_parameters("CQ-05", {"planId": "PLAN-INJECTED"})
        with self.assertRaisesRegex(ValueError, "unknown query parameters"):
            self.catalog.bind_parameters("CQ-05", {"rawTypeQL": "delete $x;"})

    def test_natural_language_router_is_bounded_to_catalog(self) -> None:
        self.assertEqual(
            self.catalog.route("R&D 소재 변경이 과거 실패 조건을 다시 만듭니까?"),
            "CQ-11",
        )
        self.assertEqual(self.catalog.route("CQ 8 결과를 보여주세요"), "CQ-08")
        with self.assertRaisesRegex(ValueError, "outside the locked"):
            self.catalog.route("오늘 서울 날씨를 알려주세요")


if __name__ == "__main__":
    unittest.main()
