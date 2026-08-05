"""Digest-verified release manifests for reproducible GROOT milestones."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Mapping


RELEASE_MANIFEST_SCHEMA_VERSION = "groot-release-manifest/1.0"


@dataclass(frozen=True)
class ReleaseManifest:
    path: Path
    payload: Mapping[str, Any]

    @property
    def release(self) -> str:
        return str(self.payload["release"])

    @property
    def digest(self) -> str:
        return sha256(self.path.read_bytes()).hexdigest()


def load_release_manifest(project_root: Path, relative_path: str) -> ReleaseManifest:
    root = project_root.resolve()
    manifest_path = (root / relative_path).resolve()
    if not manifest_path.is_relative_to(root) or not manifest_path.is_file():
        raise ValueError("release manifest path is invalid")
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    if payload.get("schemaVersion") != RELEASE_MANIFEST_SCHEMA_VERSION:
        raise ValueError("unsupported release manifest schema")
    if not str(payload.get("release", "")).startswith("v"):
        raise ValueError("release manifest version is invalid")
    artifacts = payload.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise ValueError("release manifest requires artifacts")
    roles = [artifact.get("role") for artifact in artifacts]
    if len(roles) != len(set(roles)) or any(not role for role in roles):
        raise ValueError("release artifact roles must be unique and non-empty")
    for artifact in artifacts:
        path = (root / artifact["path"]).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError("release artifact path is invalid")
        actual = sha256(path.read_bytes()).hexdigest()
        if actual != artifact.get("sha256"):
            raise ValueError(f"release artifact digest mismatch: {artifact['path']}")
    return ReleaseManifest(manifest_path, payload)
