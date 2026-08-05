"""Executable v0.2 competency answers derived from governed artifacts."""

from __future__ import annotations

from typing import Any

from groot.aas_mapping import MappingBatch, ResolutionState
from groot.projection import ProjectionSnapshot


def answer_v0_2_competency_questions(
    batch: MappingBatch,
    projection: ProjectionSnapshot,
) -> dict[str, Any]:
    if batch.identity is None:
        raise ValueError("CQ-01 requires a resolved canonical identity")
    identifiers = {
        item.source_system: item.external_id for item in batch.identity.identifiers
    }
    cq01 = {
        "aas": identifiers["aas"],
        "canonical": batch.identity.canonical_rid,
        "document": identifiers["document"],
        "erp": identifiers["erp"],
        "plm": identifiers["plm"],
        "qms": identifiers["qms"],
    }

    governed = [
        item for item in batch.assertions if item.state is ResolutionState.APPROVED
    ]
    if len(governed) != 1:
        raise ValueError("CQ-06 fixture must contain exactly one approved assertion")
    assertion = governed[0]
    cq06 = {
        "assertionStatus": assertion.state.value,
        "mappingVersion": assertion.mapping_version,
        "propertySemanticId": assertion.property_semantic_id,
        "submodelId": assertion.submodel_id,
        "submodelSemanticId": assertion.submodel_semantic_id,
        "value": assertion.value,
    }

    dependency_edges = [
        edge for edge in projection.edges if edge.kind == "supply-dependency"
    ]
    if len(dependency_edges) != 1:
        raise ValueError("CQ-07 fixture must contain exactly one supply dependency")
    dependency = dependency_edges[0]
    causal = bool(dependency.properties["reviewedCausal"])
    cq07 = {
        "causalClaim": causal,
        "classification": "reviewed-causal-claim" if causal else "dependency-only",
        "edgeKind": dependency.kind,
    }
    return {"CQ-01": cq01, "CQ-06": cq06, "CQ-07": cq07}
