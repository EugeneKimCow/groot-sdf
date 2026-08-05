from __future__ import annotations

import json
from pathlib import Path
import unittest

from groot.aas import AasPackageValidator
from groot.aas_mapping import AasMapper
from groot.competency import answer_v0_2_competency_questions
from groot.projection import PROJECTION_VERSION, build_projection


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class ProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        document = AasPackageValidator(
            PROJECT_ROOT / "aas/schema/aas-v3.2.0.json"
        ).load_and_validate(
            PROJECT_ROOT / "aas/packages/v0.2.0/supplier-cell-material.aasx"
        )
        cls.batch = AasMapper(PROJECT_ROOT / "aas/mappings/v0.2.0.json").map(document)
        cls.snapshot = build_projection(cls.batch)

    def test_projection_is_reproducible_from_authoritative_inputs(self) -> None:
        rebuilt = build_projection(self.batch)
        committed = (
            PROJECT_ROOT / "property-graph/projections/v0.2.0.json"
        ).read_text(encoding="utf-8")
        self.assertEqual(rebuilt.canonical_json(), committed)
        self.assertEqual(rebuilt.fingerprint, self.snapshot.fingerprint)

    def test_every_projection_record_carries_source_and_mapping_versions(self) -> None:
        for record in (*self.snapshot.nodes, *self.snapshot.edges):
            self.assertEqual(record.properties["projectionVersion"], PROJECTION_VERSION)
            self.assertEqual(
                record.properties["sourceSnapshotSha256"],
                self.batch.package_sha256,
            )
            self.assertEqual(record.properties["mappingVersion"], self.batch.mapping_version)

    def test_unresolved_assertion_is_not_grounded(self) -> None:
        unresolved = {
            node.node_id
            for node in self.snapshot.nodes
            if node.kind == "aas-assertion" and node.properties["status"] == "unresolved"
        }
        grounded_sources = {
            edge.source
            for edge in self.snapshot.edges
            if edge.kind == "grounded-technical-property"
        }
        self.assertTrue(unresolved)
        self.assertTrue(unresolved.isdisjoint(grounded_sources))

    def test_locked_cq_01_06_07_answers(self) -> None:
        expected = json.loads(
            (PROJECT_ROOT / "tests/gold/v0.2.0-competency-answers.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            answer_v0_2_competency_questions(self.batch, self.snapshot),
            expected,
        )


if __name__ == "__main__":
    unittest.main()
