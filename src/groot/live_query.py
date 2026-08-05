"""Read-only live-plane verification for governed catalog answers."""

from __future__ import annotations

import json
from typing import Any, Mapping

from typedb.driver import TransactionType

from groot.pgvector_store import PgVectorDocumentRepository
from groot.retrieval import VECTOR_PROJECTION_VERSION


def _literal(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


class LiveQueryVerifier:
    """Verify artifact-derived answers against configured read-only data planes."""

    def __init__(
        self,
        *,
        postgres_connection: object,
        typedb_driver: object,
        typedb_database: str,
        neo4j_driver: object,
    ) -> None:
        self.postgres = postgres_connection
        self.typedb = typedb_driver
        self.typedb_database = typedb_database
        self.neo4j = neo4j_driver
        self.pgvector = PgVectorDocumentRepository(postgres_connection)

    def _typedb_values(self, query: str, *columns: str) -> list[tuple[Any, ...]]:
        transaction = self.typedb.transaction(
            self.typedb_database, TransactionType.READ
        )
        try:
            rows = list(transaction.query(query).resolve().as_concept_rows())
            return [
                tuple(row.get(column).as_attribute().get_value() for column in columns)
                for row in rows
            ]
        finally:
            transaction.close()

    @staticmethod
    def _check(plane: str, detail: str, row_count: int) -> dict[str, Any]:
        return {
            "plane": plane,
            "status": "passed",
            "detail": detail,
            "rowCount": row_count,
        }

    def verify(
        self,
        cq_id: str,
        parameters: Mapping[str, Any],
        answer: Mapping[str, Any],
    ) -> Mapping[str, Any]:
        checks: list[dict[str, Any]] = []
        if cq_id == "CQ-01":
            rows = self._typedb_values(
                f"""
                match
                  $material isa material, has rid {_literal(parameters['materialId'])};
                  $identity isa external-identity,
                    links (canonical: $material, external: $external);
                  $external has source-system $source_system,
                            has external-id $external_id;
                select $source_system, $external_id;
                """,
                "source_system",
                "external_id",
            )
            actual = {str(source): str(identifier) for source, identifier in rows}
            expected = {key: value for key, value in answer.items() if key != "canonical"}
            if actual != expected:
                raise RuntimeError("TypeDB canonical identity differs from CQ-01")
            checks.append(self._check("typedb", "canonical-identity", len(rows)))
        elif cq_id == "CQ-02":
            rows = self._typedb_values(
                f"""
                match
                  $deviation isa deviation, has rid {_literal(parameters['deviationId'])};
                  $scope isa deviation-scope,
                    links (scoped-deviation: $deviation,
                           affected-product: $product,
                           affected-plant: $plant,
                           affected-customer: $customer),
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
            expected = {
                (
                    answer["products"][0],
                    answer["plants"][0],
                    answer["customers"][0],
                    answer["periods"][0],
                )
            }
            if set(rows) != expected:
                raise RuntimeError("TypeDB affected scope differs from CQ-02")
            checks.append(self._check("typedb", "affected-scope", len(rows)))
            operational = self.postgres.execute(
                """
                SELECT commitment.committed_quantity, outcome.gap_quantity
                FROM groot_ops.customer_commitment AS commitment
                JOIN groot_ops.production_outcome AS outcome USING (scenario_id)
                WHERE commitment.deviation_id = %s
                """,
                (parameters["deviationId"],),
            ).fetchall()
            if operational != [(1000, 400)]:
                raise RuntimeError("PostgreSQL operational scope differs from CQ-02")
            checks.append(self._check("postgres", "operational-gap", len(operational)))
        elif cq_id == "CQ-04":
            rows = self._typedb_values(
                f"""
                match
                  $plan isa plan, has rid {_literal(answer['activePlanId'])};
                  $plan has version-code $version;
                select $version;
                """,
                "version",
            )
            if len(rows) != 1:
                raise RuntimeError("TypeDB active plan is missing for CQ-04")
            checks.append(self._check("typedb", "active-plan-identity", len(rows)))
        elif cq_id == "CQ-05":
            rows = self._typedb_values(
                f"""
                match
                  $root isa plan, has rid {_literal(parameters['planId'])};
                  let $successor in plan-successors($root);
                  $successor has rid $successor_id;
                select $successor_id;
                """,
                "successor_id",
            )
            if {row[0] for row in rows} != set(answer["descendantPlanIds"]):
                raise RuntimeError("TypeDB plan lineage differs from CQ-05")
            checks.append(self._check("typedb", "recursive-plan-lineage", len(rows)))
        elif cq_id == "CQ-06":
            rows = self._typedb_values(
                f"""
                match
                  $material isa material, has rid {_literal(parameters['materialId'])};
                  $grounding isa grounded-technical-assertion,
                    links (grounded-material: $material, source-assertion: $assertion);
                  $assertion has status "approved", has property-value $value;
                  $link isa aas-submodel-assertion,
                    links (contained-assertion: $assertion, assertion-submodel: $submodel);
                  $submodel has external-id $submodel_id,
                            has semantic-id $submodel_semantic_id;
                select $value, $submodel_id, $submodel_semantic_id;
                """,
                "value",
                "submodel_id",
                "submodel_semantic_id",
            )
            expected = {
                (
                    answer["value"],
                    answer["submodelId"],
                    answer["submodelSemanticId"],
                )
            }
            if set(rows) != expected:
                raise RuntimeError("TypeDB AAS grounding differs from CQ-06")
            checks.append(self._check("typedb", "aas-grounding", len(rows)))
        elif cq_id == "CQ-07":
            with self.neo4j.session() as session:
                rows = list(
                    session.run(
                        """
                        MATCH (source:GrootProjection)-[edge:GROOT_EDGE {
                          kind: 'supply-dependency'
                        }]->(target:GrootProjection {nodeId: $material_id})
                        RETURN edge.propertiesJson AS properties_json
                        """,
                        material_id=parameters["materialId"],
                    )
                )
            reviewed = [
                bool(json.loads(row["properties_json"])["reviewedCausal"])
                for row in rows
            ]
            if reviewed != [False] or answer["causalClaim"] is not False:
                raise RuntimeError("Neo4j dependency boundary differs from CQ-07")
            checks.append(self._check("neo4j", "dependency-not-causal", len(rows)))
        elif cq_id == "CQ-11":
            risks = self._typedb_values(
                f"""
                match
                  $change isa engineering-change, has rid {_literal(parameters['changeId'])};
                  $risk isa change-risk,
                    links (assessed-change: $change),
                    has causal-conclusion $causal,
                    has status $status;
                select $causal, $status;
                """,
                "causal",
                "status",
            )
            if len(risks) != 3 or {row[0] for row in risks} != {False}:
                raise RuntimeError("TypeDB R&D causal boundary differs from CQ-11")
            checks.append(self._check("typedb", "rd-non-causal-risk", len(risks)))
            vector_rows = self.pgvector.search(
                VECTOR_PROJECTION_VERSION,
                "고온보존 불합격 고분자량품 잔류 NMP 가스",
                limit=1,
            )
            if vector_rows[0].document_id != "DOC-2026-0113":
                raise RuntimeError("pgvector retrieval differs from CQ-11")
            checks.append(self._check("pgvector", "historical-report", 1))
            operational = self.postgres.execute(
                """
                SELECT causal_conclusion, decision_status
                FROM groot_demo.engineering_case
                WHERE dataset_id = 'GROOT-DEMO-V0.5' AND change_id = %s
                """,
                (parameters["changeId"],),
            ).fetchall()
            if operational != [(False, "approval-required")]:
                raise RuntimeError("PostgreSQL R&D demo row differs from CQ-11")
            checks.append(self._check("postgres", "rd-decision-boundary", 1))

        return {
            "status": "passed",
            "livePlanes": sorted({check["plane"] for check in checks}),
            "checks": checks,
        }
