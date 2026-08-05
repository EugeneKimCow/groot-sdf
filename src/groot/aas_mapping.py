"""Versioned, deterministic AAS-to-GROOT mapping with explicit resolution states."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from groot.aas import AasDocument, iter_submodel_elements, reference_value


class ResolutionState(StrEnum):
    APPROVED = "approved"
    UNRESOLVED = "unresolved"
    STALE = "stale"


@dataclass(frozen=True)
class ExternalIdentifier:
    source_system: str
    external_id: str
    source_ref: str


@dataclass(frozen=True)
class IdentityGrounding:
    canonical_rid: str
    canonical_name: str
    aas_global_asset_id: str
    identifiers: tuple[ExternalIdentifier, ...]


@dataclass(frozen=True)
class SupplyDependency:
    supplier_rid: str
    material_rid: str
    source_ref: str
    reviewed_causal: bool


@dataclass(frozen=True)
class MappedAssertion:
    assertion_rid: str
    submodel_id: str
    submodel_semantic_id: str
    element_path: str
    property_semantic_id: str
    value: str
    predicate: str | None
    unit: str | None
    state: ResolutionState
    mapping_version: str
    package_sha256: str


@dataclass(frozen=True)
class MappingBatch:
    package_rid: str
    package_format: str
    package_sha256: str
    environment_sha256: str
    mapping_version: str
    identity: IdentityGrounding | None
    assertions: tuple[MappedAssertion, ...]
    dependencies: tuple[SupplyDependency, ...]

    @property
    def governed_assertions(self) -> tuple[MappedAssertion, ...]:
        return tuple(item for item in self.assertions if item.state is ResolutionState.APPROVED)


def _parse_instant(value: str) -> datetime:
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    instant = datetime.fromisoformat(normalized)
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError(f"instant must be timezone-aware: {value}")
    return instant.astimezone(UTC)


class AasMapper:
    def __init__(self, catalog_path: Path):
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        self.mapping_version = str(catalog["mappingVersion"])
        self.as_of = _parse_instant(str(catalog["asOf"]))
        self.metamodel_version = str(catalog["metamodelVersion"])
        self._identity_by_asset = {
            str(item["aasGlobalAssetId"]): item for item in catalog["identityMappings"]
        }
        self._property_by_semantic_id = {
            str(item["semanticId"]): item for item in catalog["propertyMappings"]
        }
        self._profile_by_semantic_id = {
            str(item["semanticId"]): item for item in catalog["submodelProfiles"]
        }
        self._dependencies = tuple(
            SupplyDependency(
                supplier_rid=str(item["supplierRid"]),
                material_rid=str(item["materialRid"]),
                source_ref=str(item["sourceRef"]),
                reviewed_causal=bool(item["reviewedCausal"]),
            )
            for item in catalog["supplyDependencies"]
        )

    def map(self, document: AasDocument) -> MappingBatch:
        environment = document.environment
        identity = self._map_identity(environment)
        assertions: list[MappedAssertion] = []
        for submodel in environment.get("submodels", []):
            if not isinstance(submodel, dict):
                continue
            submodel_semantic_id = reference_value(submodel.get("semanticId"))
            if submodel_semantic_id not in self._profile_by_semantic_id:
                continue
            updated_at = _parse_instant(str(submodel["administration"]["updatedAt"]))
            profile = self._profile_by_semantic_id[str(submodel_semantic_id)]
            minimum_updated_at = _parse_instant(str(profile["minimumUpdatedAt"]))
            stale = updated_at < minimum_updated_at or updated_at > self.as_of
            for element_path, element in iter_submodel_elements(
                submodel.get("submodelElements")
            ):
                if element.get("modelType") != "Property":
                    continue
                semantic_id = reference_value(element.get("semanticId")) or ""
                property_mapping = self._property_by_semantic_id.get(semantic_id)
                if stale:
                    state = ResolutionState.STALE
                elif property_mapping is None or identity is None:
                    state = ResolutionState.UNRESOLVED
                else:
                    state = ResolutionState.APPROVED
                assertion_key = "\x1f".join(
                    (
                        document.package_sha256,
                        str(submodel["id"]),
                        element_path,
                        self.mapping_version,
                    )
                )
                assertions.append(
                    MappedAssertion(
                        assertion_rid=f"AAS-ASSERT-{sha256(assertion_key.encode()).hexdigest()[:24]}",
                        submodel_id=str(submodel["id"]),
                        submodel_semantic_id=str(submodel_semantic_id),
                        element_path=element_path,
                        property_semantic_id=semantic_id,
                        value=str(element.get("value", "")),
                        predicate=(
                            str(property_mapping["predicate"])
                            if property_mapping is not None
                            else None
                        ),
                        unit=(
                            str(property_mapping["unit"])
                            if property_mapping is not None
                            else None
                        ),
                        state=state,
                        mapping_version=self.mapping_version,
                        package_sha256=document.package_sha256,
                    )
                )
        return MappingBatch(
            package_rid=f"AAS-PKG-{document.package_sha256[:24]}",
            package_format=document.package_format,
            package_sha256=document.package_sha256,
            environment_sha256=document.environment_sha256,
            mapping_version=self.mapping_version,
            identity=identity,
            assertions=tuple(sorted(assertions, key=lambda item: item.element_path)),
            dependencies=self._dependencies,
        )

    def _map_identity(self, environment: dict[str, Any]) -> IdentityGrounding | None:
        shells = environment.get("assetAdministrationShells")
        if not isinstance(shells, list) or not shells:
            return None
        asset_information = shells[0].get("assetInformation", {})
        global_asset_id = asset_information.get("globalAssetId")
        if not isinstance(global_asset_id, str):
            return None
        configured = self._identity_by_asset.get(global_asset_id)
        if configured is None:
            return None
        identifiers = [
            ExternalIdentifier(
                source_system=str(item["sourceSystem"]),
                external_id=str(item["externalId"]),
                source_ref=str(item["sourceRef"]),
            )
            for item in configured["identifiers"]
        ]
        identifiers.append(
            ExternalIdentifier(
                source_system="aas",
                external_id=global_asset_id,
                source_ref=f"aas:{shells[0]['id']}",
            )
        )
        return IdentityGrounding(
            canonical_rid=str(configured["canonicalRid"]),
            canonical_name=str(configured["canonicalName"]),
            aas_global_asset_id=global_asset_id,
            identifiers=tuple(identifiers),
        )
