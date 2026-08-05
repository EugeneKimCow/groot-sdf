"""Offline AAS/AASX validation and a small BaSyx repository client."""

from __future__ import annotations

from base64 import urlsafe_b64encode
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import posixpath
from typing import Any, Iterator
from urllib import error, request
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from jsonschema import Draft201909Validator


AASX_ORIGIN_REL = "http://admin-shell.io/aasx/relationships/aasx-origin"
AAS_SPEC_REL = "http://admin-shell.io/aasx/relationships/aas-spec"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
TECHNICAL_DATA_SEMANTIC_ID = "0173-1#01-AHX837#002"
TECHNICAL_DATA_VERSION = "2.0.1"


class AasValidationError(ValueError):
    """Raised when a received package fails a deterministic validation gate."""


@dataclass(frozen=True)
class AasDocument:
    package_path: Path
    package_format: str
    package_sha256: str
    environment_sha256: str
    environment: dict[str, Any]
    environment_member: str


def reference_value(reference: object) -> str | None:
    if not isinstance(reference, dict):
        return None
    keys = reference.get("keys")
    if not isinstance(keys, list) or not keys or not isinstance(keys[0], dict):
        return None
    value = keys[0].get("value")
    return value if isinstance(value, str) and value else None


def iter_submodel_elements(
    elements: object,
    prefix: str = "",
) -> Iterator[tuple[str, dict[str, Any]]]:
    if not isinstance(elements, list):
        return
    for index, element in enumerate(elements):
        if not isinstance(element, dict):
            continue
        segment = element.get("idShort") or f"[{index}]"
        path = f"{prefix}.{segment}" if prefix else str(segment)
        yield path, element
        children = element.get("value")
        if isinstance(children, list):
            yield from iter_submodel_elements(children, path)


class AasPackageValidator:
    """Validate IDTA 3.2 JSON and the selected Technical Data profile offline."""

    def __init__(self, schema_path: Path):
        self.schema_path = schema_path
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        Draft201909Validator.check_schema(schema)
        self._validator = Draft201909Validator(schema)

    def load_and_validate(self, package_path: Path) -> AasDocument:
        package_bytes = package_path.read_bytes()
        package_digest = sha256(package_bytes).hexdigest()

        if package_path.suffix.lower() == ".json":
            environment_bytes = package_bytes
            environment_member = package_path.name
            package_format = "json"
        elif package_path.suffix.lower() == ".aasx":
            environment_member, environment_bytes = self._read_aasx(package_path)
            package_format = "aasx"
        else:
            raise AasValidationError(f"unsupported AAS package format: {package_path.suffix}")

        try:
            environment = json.loads(environment_bytes)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AasValidationError(f"invalid AAS JSON: {exc}") from exc
        if not isinstance(environment, dict):
            raise AasValidationError("AAS environment must be a JSON object")

        schema_errors = sorted(
            self._validator.iter_errors(environment),
            key=lambda item: tuple(str(part) for part in item.absolute_path),
        )
        if schema_errors:
            first = schema_errors[0]
            location = ".".join(str(part) for part in first.absolute_path) or "$"
            raise AasValidationError(f"metamodel validation failed at {location}: {first.message}")

        self._validate_technical_data_profile(environment)
        return AasDocument(
            package_path=package_path,
            package_format=package_format,
            package_sha256=package_digest,
            environment_sha256=sha256(environment_bytes).hexdigest(),
            environment=environment,
            environment_member=environment_member,
        )

    def _read_aasx(self, package_path: Path) -> tuple[str, bytes]:
        try:
            archive = ZipFile(package_path)
        except BadZipFile as exc:
            raise AasValidationError("AASX is not a valid ZIP/OPC package") from exc
        with archive:
            member_names = archive.namelist()
            names = set(member_names)
            if len(names) != len(member_names):
                raise AasValidationError("AASX contains duplicate member paths")
            if len(names) > 256 or sum(item.file_size for item in archive.infolist()) > 64 * 1024 * 1024:
                raise AasValidationError("AASX exceeds the v0.2 package limits")
            for info in archive.infolist():
                name = info.filename
                path = PurePosixPath(name)
                if path.is_absolute() or ".." in path.parts:
                    raise AasValidationError(f"unsafe AASX member path: {name}")
                if info.flag_bits & 0x1:
                    raise AasValidationError("encrypted AASX members are not supported")
            for required in ("[Content_Types].xml", "_rels/.rels"):
                if required not in names:
                    raise AasValidationError(f"AASX is missing {required}")

            origin = self._relationship_target(archive.read("_rels/.rels"), AASX_ORIGIN_REL)
            origin = origin.lstrip("/")
            if origin not in names:
                raise AasValidationError("AASX origin relationship target is missing")
            origin_path = PurePosixPath(origin)
            origin_rels = str(origin_path.parent / "_rels" / f"{origin_path.name}.rels")
            if origin_rels not in names:
                raise AasValidationError("AASX origin relationship part is missing")

            spec_target = self._relationship_target(archive.read(origin_rels), AAS_SPEC_REL)
            spec_member = (
                spec_target.lstrip("/")
                if spec_target.startswith("/")
                else posixpath.normpath(
                    posixpath.join(str(origin_path.parent), spec_target)
                )
            )
            if spec_member not in names or not spec_member.lower().endswith(".json"):
                raise AasValidationError("AASX must reference a JSON aas-spec member")
            return spec_member, archive.read(spec_member)

    @staticmethod
    def _relationship_target(xml_bytes: bytes, relationship_type: str) -> str:
        try:
            root = ElementTree.fromstring(xml_bytes)
        except ElementTree.ParseError as exc:
            raise AasValidationError("invalid OPC relationship XML") from exc
        matches = [
            item.get("Target")
            for item in root.findall(f"{{{REL_NS}}}Relationship")
            if item.get("Type") == relationship_type
        ]
        if len(matches) != 1 or not matches[0]:
            raise AasValidationError(
                f"expected exactly one OPC relationship of type {relationship_type}"
            )
        return str(matches[0])

    @staticmethod
    def _validate_technical_data_profile(environment: dict[str, Any]) -> None:
        submodels = environment.get("submodels")
        if not isinstance(submodels, list):
            raise AasValidationError("environment must contain submodels")
        supported = [
            item
            for item in submodels
            if isinstance(item, dict)
            and reference_value(item.get("semanticId")) == TECHNICAL_DATA_SEMANTIC_ID
        ]
        if not supported:
            raise AasValidationError("IDTA 02003 Technical Data submodel is required")
        for submodel in supported:
            administration = submodel.get("administration")
            if not isinstance(administration, dict):
                raise AasValidationError("Technical Data administration is required")
            if (administration.get("version"), administration.get("revision")) != ("2", "0"):
                raise AasValidationError(
                    f"unsupported Technical Data version; expected {TECHNICAL_DATA_VERSION} profile"
                )
            properties = [
                (path, element)
                for path, element in iter_submodel_elements(submodel.get("submodelElements"))
                if element.get("modelType") == "Property"
            ]
            if not properties:
                raise AasValidationError("Technical Data submodel has no Property assertions")
            for path, element in properties:
                if reference_value(element.get("semanticId")) is None:
                    raise AasValidationError(f"Technical Data Property lacks semanticId: {path}")


class BaSyxAasRepositoryClient:
    """Idempotently store and retrieve validated environments through BaSyx V3 APIs."""

    def __init__(self, base_url: str, timeout: float = 10.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    @staticmethod
    def _identifier(value: str) -> str:
        return urlsafe_b64encode(value.encode("utf-8")).decode("ascii").rstrip("=")

    def health(self) -> dict[str, Any]:
        return self._json_request("GET", "/actuator/health")

    def store_environment(self, environment: dict[str, Any]) -> dict[str, Any]:
        stored_submodels = []
        for submodel in environment.get("submodels", []):
            stored_submodels.append(
                self._upsert("/submodels", str(submodel["id"]), submodel)
            )
        stored_shells = []
        for shell in environment.get("assetAdministrationShells", []):
            stored_shells.append(self._upsert("/shells", str(shell["id"]), shell))
        return {
            "assetAdministrationShells": stored_shells,
            "submodels": stored_submodels,
        }

    def get_shell(self, identifier: str) -> dict[str, Any]:
        return self._json_request("GET", f"/shells/{self._identifier(identifier)}")

    def get_submodel(self, identifier: str) -> dict[str, Any]:
        return self._json_request("GET", f"/submodels/{self._identifier(identifier)}")

    def _upsert(
        self,
        collection_path: str,
        identifier: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        try:
            return self._json_request("POST", collection_path, payload)
        except RuntimeError as exc:
            if "HTTP 409" not in str(exc):
                raise
        return self._json_request(
            "PUT",
            f"{collection_path}/{self._identifier(identifier)}",
            payload,
        )

    def _json_request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        req = request.Request(self.base_url + path, data=body, headers=headers, method=method)
        try:
            with request.urlopen(req, timeout=self.timeout) as response:
                response_bytes = response.read()
                decoded = (
                    payload
                    if not response_bytes and payload is not None
                    else json.loads(response_bytes.decode("utf-8"))
                )
        except (error.HTTPError, error.URLError, TimeoutError) as exc:
            detail = exc.read().decode("utf-8", errors="replace") if isinstance(exc, error.HTTPError) else str(exc)
            status = f" HTTP {exc.code}" if isinstance(exc, error.HTTPError) else ""
            raise RuntimeError(
                f"BaSyx request failed:{status} {method} {path}: {detail}"
            ) from exc
        if not isinstance(decoded, dict):
            raise RuntimeError(f"BaSyx returned a non-object response for {method} {path}")
        return decoded
