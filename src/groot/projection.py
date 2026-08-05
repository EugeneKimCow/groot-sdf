"""Deterministic Neo4j projection derived from governed AAS mapping results."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from typing import Any

from groot.aas_mapping import MappingBatch, ResolutionState


PROJECTION_VERSION = "groot-neo4j-projection/0.2.0"


@dataclass(frozen=True)
class ProjectionNode:
    node_id: str
    kind: str
    properties: dict[str, Any]


@dataclass(frozen=True)
class ProjectionEdge:
    edge_id: str
    source: str
    target: str
    kind: str
    properties: dict[str, Any]


@dataclass(frozen=True)
class ProjectionSnapshot:
    projection_version: str
    source_snapshot_sha256: str
    mapping_version: str
    nodes: tuple[ProjectionNode, ...]
    edges: tuple[ProjectionEdge, ...]

    def canonical_payload(self) -> dict[str, Any]:
        return {
            "edges": [asdict(item) for item in self.edges],
            "mappingVersion": self.mapping_version,
            "nodes": [asdict(item) for item in self.nodes],
            "projectionVersion": self.projection_version,
            "sourceSnapshotSha256": self.source_snapshot_sha256,
        }

    def canonical_json(self) -> str:
        return json.dumps(
            self.canonical_payload(),
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ) + "\n"

    @property
    def fingerprint(self) -> str:
        return sha256(self.canonical_json().encode("utf-8")).hexdigest()


def build_projection(batch: MappingBatch) -> ProjectionSnapshot:
    provenance = {
        "mappingVersion": batch.mapping_version,
        "projectionVersion": PROJECTION_VERSION,
        "sourceSnapshotSha256": batch.package_sha256,
    }
    nodes: dict[str, ProjectionNode] = {}
    edges: list[ProjectionEdge] = []

    nodes[batch.package_rid] = ProjectionNode(
        batch.package_rid,
        "aas-package",
        {**provenance, "format": batch.package_format},
    )
    identity = batch.identity
    if identity is not None:
        nodes[identity.canonical_rid] = ProjectionNode(
            identity.canonical_rid,
            "material",
            {**provenance, "name": identity.canonical_name},
        )
        for external in identity.identifiers:
            external_node_id = f"external:{external.source_system}:{external.external_id}"
            nodes[external_node_id] = ProjectionNode(
                external_node_id,
                "external-identifier",
                {
                    **provenance,
                    "externalId": external.external_id,
                    "sourceRef": external.source_ref,
                    "sourceSystem": external.source_system,
                },
            )
            edge_id = f"identifies:{external_node_id}:{identity.canonical_rid}"
            edges.append(
                ProjectionEdge(
                    edge_id,
                    external_node_id,
                    identity.canonical_rid,
                    "identifies",
                    {**provenance, "sourceRef": external.source_ref},
                )
            )

    for assertion in batch.assertions:
        nodes[assertion.assertion_rid] = ProjectionNode(
            assertion.assertion_rid,
            "aas-assertion",
            {
                **provenance,
                "elementPath": assertion.element_path,
                "semanticId": assertion.property_semantic_id,
                "status": assertion.state.value,
                "value": assertion.value,
            },
        )
        if assertion.state is ResolutionState.APPROVED and identity is not None:
            edge_id = f"technical-property:{assertion.assertion_rid}:{identity.canonical_rid}"
            edges.append(
                ProjectionEdge(
                    edge_id,
                    assertion.assertion_rid,
                    identity.canonical_rid,
                    "grounded-technical-property",
                    {
                        **provenance,
                        "predicate": assertion.predicate,
                        "unit": assertion.unit,
                    },
                )
            )

    for dependency in batch.dependencies:
        nodes.setdefault(
            dependency.supplier_rid,
            ProjectionNode(
                dependency.supplier_rid,
                "supplier",
                {**provenance},
            ),
        )
        edge_id = f"supply-dependency:{dependency.supplier_rid}:{dependency.material_rid}"
        edges.append(
            ProjectionEdge(
                edge_id,
                dependency.supplier_rid,
                dependency.material_rid,
                "supply-dependency",
                {
                    **provenance,
                    "reviewedCausal": dependency.reviewed_causal,
                    "sourceRef": dependency.source_ref,
                },
            )
        )

    return ProjectionSnapshot(
        projection_version=PROJECTION_VERSION,
        source_snapshot_sha256=batch.package_sha256,
        mapping_version=batch.mapping_version,
        nodes=tuple(sorted(nodes.values(), key=lambda item: item.node_id)),
        edges=tuple(sorted(edges, key=lambda item: item.edge_id)),
    )


class Neo4jProjectionRepository:
    """Replace one versioned projection and provide a deterministic database fingerprint."""

    def __init__(self, driver: object):
        self.driver = driver

    def rebuild(self, snapshot: ProjectionSnapshot) -> str:
        with self.driver.session() as session:
            session.run(
                "MATCH (n:GrootProjection {projectionVersion: $version}) DETACH DELETE n",
                version=snapshot.projection_version,
            ).consume()
            for node in snapshot.nodes:
                session.run(
                    """
                    CREATE (n:GrootProjection {
                      nodeId: $node_id,
                      projectionVersion: $projection_version,
                      kind: $kind,
                      propertiesJson: $properties_json
                    })
                    """,
                    node_id=node.node_id,
                    projection_version=snapshot.projection_version,
                    kind=node.kind,
                    properties_json=json.dumps(node.properties, ensure_ascii=False, sort_keys=True),
                ).consume()
            for edge in snapshot.edges:
                session.run(
                    """
                    MATCH (source:GrootProjection {
                      nodeId: $source, projectionVersion: $projection_version
                    })
                    MATCH (target:GrootProjection {
                      nodeId: $target, projectionVersion: $projection_version
                    })
                    CREATE (source)-[:GROOT_EDGE {
                      edgeId: $edge_id,
                      kind: $kind,
                      propertiesJson: $properties_json,
                      projectionVersion: $projection_version
                    }]->(target)
                    """,
                    source=edge.source,
                    target=edge.target,
                    edge_id=edge.edge_id,
                    kind=edge.kind,
                    properties_json=json.dumps(edge.properties, ensure_ascii=False, sort_keys=True),
                    projection_version=snapshot.projection_version,
                ).consume()
        return self.fingerprint(snapshot.projection_version)

    def fingerprint(self, projection_version: str) -> str:
        with self.driver.session() as session:
            node_rows = [
                dict(record)
                for record in session.run(
                    """
                    MATCH (n:GrootProjection {projectionVersion: $version})
                    RETURN n.nodeId AS node_id, n.kind AS kind,
                           n.propertiesJson AS properties_json
                    ORDER BY node_id
                    """,
                    version=projection_version,
                )
            ]
            edge_rows = [
                dict(record)
                for record in session.run(
                    """
                    MATCH (source:GrootProjection {projectionVersion: $version})
                          -[edge:GROOT_EDGE {projectionVersion: $version}]->
                          (target:GrootProjection {projectionVersion: $version})
                    RETURN edge.edgeId AS edge_id, source.nodeId AS source,
                           target.nodeId AS target, edge.kind AS kind,
                           edge.propertiesJson AS properties_json
                    ORDER BY edge_id
                    """,
                    version=projection_version,
                )
            ]
        payload = {"edges": edge_rows, "nodes": node_rows, "projectionVersion": projection_version}
        canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return sha256(canonical.encode("utf-8")).hexdigest()
