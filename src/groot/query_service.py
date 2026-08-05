"""Governed, evidence-bearing CQ execution over locked GROOT artifacts."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Mapping, Protocol

from groot.aas import AasPackageValidator
from groot.aas_mapping import AasMapper
from groot.competency import answer_v0_2_competency_questions
from groot.demo import load_demo_dataset
from groot.projection import build_projection
from groot.query_catalog import QueryCatalog, QueryCatalogEntry, load_query_catalog
from groot.rd import derive_change_risk_answer, load_rd_scenario
from groot.release import load_release_manifest


GOVERNED_ANSWER_SCHEMA_VERSION = "groot-governed-answer/0.5.0"


class QueryVerifier(Protocol):
    def verify(
        self,
        cq_id: str,
        parameters: Mapping[str, Any],
        answer: Mapping[str, Any],
    ) -> Mapping[str, Any]: ...


class IntentResolver(Protocol):
    def resolve(self, question: str) -> Mapping[str, Any]: ...


class GovernedQueryService:
    """Execute only catalogued competency handlers with content-addressed evidence."""

    def __init__(
        self,
        project_root: Path,
        catalog: QueryCatalog | None = None,
        verifier: QueryVerifier | None = None,
        intent_resolver: IntentResolver | None = None,
    ) -> None:
        self.root = project_root.resolve()
        self.catalog = catalog or load_query_catalog(self.root)
        self.verifier = verifier
        self.intent_resolver = intent_resolver
        document = AasPackageValidator(
            self.root / "aas/schema/aas-v3.2.0.json"
        ).load_and_validate(
            self.root / "aas/packages/v0.2.0/supplier-cell-material.aasx"
        )
        batch = AasMapper(self.root / "aas/mappings/v0.2.0.json").map(document)
        self._v0_2 = answer_v0_2_competency_questions(batch, build_projection(batch))
        self._ledger = self._load_json("evidence-ledger/v0.3.0/assessment.json")
        self._rd_package = load_rd_scenario(self.root)
        self._rd_answer = derive_change_risk_answer(self._rd_package)
        self._demo = load_demo_dataset(self.root)

    def _load_json(self, relative_path: str) -> dict[str, Any]:
        path = (self.root / relative_path).resolve()
        if not path.is_relative_to(self.root) or not path.is_file():
            raise ValueError("query evidence path is invalid")
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("query evidence JSON must be an object")
        return payload

    def list_catalog(self) -> list[dict[str, Any]]:
        return [
            {
                "cqId": entry.cq_id,
                "questionKo": entry.question_ko,
                "planes": list(entry.planes),
                "parameters": {
                    name: {
                        "allowed": list(contract["allowed"]),
                        "default": contract["default"],
                    }
                    for name, contract in entry.parameters.items()
                },
            }
            for entry in self.catalog.entries.values()
        ]

    def query_text(
        self,
        question: str,
        parameters: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        resolution: Mapping[str, Any]
        if self.intent_resolver is None:
            cq_id = self.catalog.route(question)
            resolution = {
                "cqId": cq_id,
                "mode": "deterministic-catalog",
                "trustStatus": "catalog-validated",
            }
        else:
            resolution = self.intent_resolver.resolve(question)
            cq_id = str(resolution["cqId"])
            self.catalog.get(cq_id)
        response = self.execute(cq_id, parameters)
        response.pop("fingerprint")
        response["request"]["naturalLanguageQuestion"] = question
        response["request"]["routing"] = dict(resolution)
        response["fingerprint"] = self._response_fingerprint(response)
        return response

    def execute(
        self,
        cq_id: str,
        parameters: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        entry = self.catalog.get(cq_id)
        bound = self.catalog.bind_parameters(cq_id, parameters)
        answer = self._dispatch(entry, bound)
        evidence = self._evidence(entry)
        causal_status, authority_status = self._boundaries(entry.cq_id)
        verification: Mapping[str, Any] = {
            "status": "artifact-verified",
            "livePlanes": [],
            "checks": [],
        }
        if self.verifier is not None:
            verification = self.verifier.verify(entry.cq_id, bound, answer)
            if verification.get("status") != "passed":
                raise RuntimeError("live query verification did not pass")
        response: dict[str, Any] = {
            "schemaVersion": GOVERNED_ANSWER_SCHEMA_VERSION,
            "catalogId": self.catalog.catalog_id,
            "request": {"cqId": entry.cq_id, "parameters": bound},
            "questionKo": entry.question_ko,
            "summaryKo": self._summary(entry.cq_id, answer),
            "answer": answer,
            "logicalAsOf": self._logical_as_of(entry.cq_id),
            "causalStatus": causal_status,
            "authority": {
                "status": authority_status,
                "autonomousExecutionAllowed": False,
            },
            "planes": list(entry.planes),
            "evidence": evidence,
            "verification": dict(verification),
        }
        response["fingerprint"] = self._response_fingerprint(response)
        return response

    @staticmethod
    def _response_fingerprint(response: Mapping[str, Any]) -> str:
        canonical = json.dumps(
            response, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        return sha256(canonical.encode("utf-8")).hexdigest()

    def _dispatch(
        self,
        entry: QueryCatalogEntry,
        parameters: Mapping[str, Any],
    ) -> dict[str, Any]:
        cq_id = entry.cq_id
        if cq_id in {"CQ-01", "CQ-06", "CQ-07"}:
            return dict(self._v0_2[cq_id])
        if cq_id in {"CQ-02", "CQ-03", "CQ-04", "CQ-08", "CQ-09", "CQ-12"}:
            return dict(self._ledger["competencyAnswers"][cq_id])
        if cq_id == "CQ-05":
            plan_id = str(parameters["planId"])
            if plan_id == "SOP-PLAN-2026-W29-v1":
                return dict(self._ledger["competencyAnswers"][cq_id])
            descendants = [
                plan["planId"]
                for plan in self._demo.payload["planVersions"]
                if plan["parentPlanId"] == plan_id
            ]
            return {"ancestorPlanId": plan_id, "descendantPlanIds": descendants}
        if cq_id == "CQ-10":
            release = str(parameters["release"])
            manifest = load_release_manifest(
                self.root, f"releases/{release}/manifest.json"
            )
            return {
                "release": release,
                "releaseManifest": str(manifest.path.relative_to(self.root)),
                "releaseManifestSha256": manifest.digest,
                "verifiedArtifactRoles": [
                    artifact["role"] for artifact in manifest.payload["artifacts"]
                ],
                "replayable": True,
            }
        if cq_id == "CQ-11":
            return dict(self._rd_answer)
        raise AssertionError(f"catalog handler is not implemented: {entry.handler}")

    def _evidence(self, entry: QueryCatalogEntry) -> list[dict[str, str]]:
        evidence = []
        for relative_path in entry.evidence_artifacts:
            path = (self.root / relative_path).resolve()
            if not path.is_relative_to(self.root) or not path.is_file():
                raise ValueError("catalog evidence path is invalid")
            evidence.append(
                {
                    "locator": relative_path,
                    "sha256": sha256(path.read_bytes()).hexdigest(),
                }
            )
        return evidence

    @staticmethod
    def _boundaries(cq_id: str) -> tuple[str, str]:
        return {
            "CQ-01": ("not-applicable", "informational"),
            "CQ-02": ("scope-only", "informational"),
            "CQ-03": ("not-applicable", "not-authorized"),
            "CQ-04": ("not-applicable", "informational"),
            "CQ-05": ("not-applicable", "informational"),
            "CQ-06": ("not-applicable", "informational"),
            "CQ-07": ("dependency-only", "informational"),
            "CQ-08": ("reviewed-counterfactual", "informational"),
            "CQ-09": ("not-applicable", "prohibited-option"),
            "CQ-10": ("not-applicable", "informational"),
            "CQ-11": ("non-causal-condition-match", "approval-required"),
            "CQ-12": ("unresolved", "human-review-required"),
        }[cq_id]

    def _logical_as_of(self, cq_id: str) -> str:
        if cq_id in {"CQ-01", "CQ-06", "CQ-07"}:
            return "2026-08-05T00:00:00+09:00"
        if cq_id == "CQ-11":
            return str(self._rd_package.scenario["logicalAsOf"])
        if cq_id == "CQ-10":
            return "2026-08-05T18:00:00+09:00"
        return str(self._ledger["logicalAsOf"])

    @staticmethod
    def _summary(cq_id: str, answer: Mapping[str, Any]) -> str:
        if cq_id == "CQ-01":
            return f"정규 소재 식별자는 {answer['canonical']}입니다."
        if cq_id == "CQ-03":
            return f"대체 공급자 자격 상태는 {answer['status']}입니다."
        if cq_id == "CQ-04":
            return f"약속 당시 활성 계획은 {answer['activePlanId']}입니다."
        if cq_id == "CQ-05":
            return f"후속 계획은 {len(answer['descendantPlanIds'])}개입니다."
        if cq_id == "CQ-06":
            return f"기술 속성은 {answer['assertionStatus']} 상태입니다."
        return {
            "CQ-02": "지연 영향 범위가 제품·공장·고객·기간으로 확인되었습니다.",
            "CQ-07": "그래프 경로는 의존성일 뿐 인과 증명이 아닙니다.",
            "CQ-08": "검토된 반사실에서 공급 지연 제거 시 편차가 사라집니다.",
            "CQ-09": "자격 보류로 인해 수치상 유리한 대안이 금지됩니다.",
            "CQ-10": "릴리스 매니페스트의 모든 선언 산출물이 검증되었습니다.",
            "CQ-11": "과거 실패 조건은 일치하지만 설계 간 인과성은 확정되지 않았습니다.",
            "CQ-12": "미해결 주장은 사람의 추가 검토가 필요합니다.",
        }[cq_id]
