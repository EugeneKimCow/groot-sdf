"""Trusted TypeDB writer for validated, versioned AAS mapping batches."""

from __future__ import annotations

from hashlib import sha256
import json

from typedb.driver import TransactionType

from groot.aas_mapping import MappingBatch, ResolutionState


def _literal(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


class AasTypeDBRepository:
    def __init__(self, driver: object, database: str):
        self.driver = driver
        self.database = database

    def ingest(self, batch: MappingBatch) -> None:
        if batch.governed_assertions and batch.identity is None:
            raise ValueError("approved assertions require a resolved canonical identity")
        query = self._insert_query(batch)
        transaction = self.driver.transaction(self.database, TransactionType.WRITE)
        try:
            answer = transaction.query(query).resolve()
            list(answer.as_concept_rows())
            transaction.commit()
        finally:
            if transaction.is_open():
                transaction.close()

    @staticmethod
    def _insert_query(batch: MappingBatch) -> str:
        lines = [
            "insert",
            "  $package isa aas-package,",
            f"    has rid {_literal(batch.package_rid)},",
            f"    has content-sha256 {_literal(batch.package_sha256)},",
            f"    has environment-sha256 {_literal(batch.environment_sha256)},",
            f"    has package-format {_literal(batch.package_format)},",
            f"    has mapping-version {_literal(batch.mapping_version)};",
        ]

        identity = batch.identity
        if identity is not None:
            lines.extend(
                [
                    "  $material isa material,",
                    f"    has rid {_literal(identity.canonical_rid)},",
                    f"    has name {_literal(identity.canonical_name)};",
                ]
            )
            for index, external in enumerate(identity.identifiers):
                rid_seed = "\x1f".join((external.source_system, external.external_id))
                external_rid = f"EXT-{sha256(rid_seed.encode()).hexdigest()[:20]}"
                lines.extend(
                    [
                        f"  $external{index} isa external-record,",
                        f"    has rid {_literal(external_rid)},",
                        f"    has source-system {_literal(external.source_system)},",
                        f"    has external-id {_literal(external.external_id)},",
                        f"    has source-ref {_literal(external.source_ref)};",
                        "  external-identity(",
                        f"    canonical: $material, external: $external{index}",
                        f"  ) has mapping-version {_literal(batch.mapping_version)},",
                        f"    has source-ref {_literal(external.source_ref)};",
                    ]
                )

        submodel_ids = sorted({item.submodel_id for item in batch.assertions})
        submodel_variables: dict[str, str] = {}
        for index, submodel_id in enumerate(submodel_ids):
            variable = f"submodel{index}"
            submodel_variables[submodel_id] = variable
            semantic_id = next(
                item.submodel_semantic_id
                for item in batch.assertions
                if item.submodel_id == submodel_id
            )
            submodel_rid = f"AAS-SM-{sha256(submodel_id.encode()).hexdigest()[:24]}"
            lines.extend(
                [
                    f"  ${variable} isa aas-submodel,",
                    f"    has rid {_literal(submodel_rid)},",
                    f"    has external-id {_literal(submodel_id)},",
                    f"    has semantic-id {_literal(semantic_id)},",
                    '    has version-code "2.0.1";',
                    "  aas-package-content(",
                    f"    source-package: $package, contained-submodel: ${variable}",
                    f"  ) has source-ref {_literal(batch.package_sha256)};",
                ]
            )

        for index, assertion in enumerate(batch.assertions):
            variable = f"assertion{index}"
            source_ref = (
                f"aas:{batch.package_sha256}:{assertion.submodel_id}:{assertion.element_path}"
            )
            lines.extend(
                [
                    f"  ${variable} isa aas-assertion,",
                    f"    has rid {_literal(assertion.assertion_rid)},",
                    f"    has semantic-id {_literal(assertion.property_semantic_id)},",
                    f"    has element-path {_literal(assertion.element_path)},",
                    f"    has property-value {_literal(assertion.value)},",
                    f"    has status {_literal(assertion.state.value)},",
                    f"    has mapping-version {_literal(batch.mapping_version)},",
                    f"    has source-ref {_literal(source_ref)};",
                    "  aas-submodel-assertion(",
                    f"    assertion-submodel: ${submodel_variables[assertion.submodel_id]},",
                    f"    contained-assertion: ${variable}",
                    f"  ) has source-ref {_literal(source_ref)};",
                ]
            )
            if assertion.state is ResolutionState.APPROVED:
                lines.extend(
                    [
                        "  grounded-technical-assertion(",
                        f"    source-assertion: ${variable}, grounded-material: $material",
                        f"  ) has assertion-kind {_literal(str(assertion.predicate))},",
                        f"    has unit-code {_literal(str(assertion.unit))},",
                        f"    has mapping-version {_literal(batch.mapping_version)},",
                        f"    has source-ref {_literal(source_ref)};",
                    ]
                )
        return "\n".join(lines)
