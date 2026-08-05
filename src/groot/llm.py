"""Untrusted LLM proposal boundary for GROOT.

The client in this module can ask an OpenAI-compatible endpoint for structured
proposals.  It deliberately cannot execute TypeQL or authorize a proposal.  Query
activation remains the responsibility of :mod:`groot.query_safety` and its external
scope and fixture approvals.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
import re
from types import MappingProxyType
from typing import Any, Mapping, Protocol, Sequence
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, ValidationError


DEFAULT_LLM_BASE_URL = "http://localhost:12434/engines/llama.cpp/v1"
DEFAULT_LLM_SOURCE_MODEL = "hf.co/unsloth/Qwen3.5-35B-A3B-GGUF:Q5_K_M"
DEFAULT_LLM_MODEL = "groot/qwen3.5-35b-a3b:q5-k-m-64k"
_LOCAL_HOSTS = frozenset(
    {"localhost", "127.0.0.1", "::1", "model-runner.docker.internal"}
)
_SCHEMA_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
_MESSAGE_ROLES = frozenset({"system", "developer", "user", "assistant"})


class LLMError(RuntimeError):
    """Base error raised by the LLM boundary."""


class LLMConfigurationError(LLMError):
    """The endpoint or generation configuration is unsafe or invalid."""


class LLMTransportError(LLMError):
    """The configured serving endpoint could not return a valid response."""


class LLMContractError(LLMError):
    """A model response failed the deterministic response contract."""


def _environment_flag(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class LLMSettings:
    """Provider-neutral settings with a local-only endpoint policy by default."""

    base_url: str = DEFAULT_LLM_BASE_URL
    model: str = DEFAULT_LLM_MODEL
    api_key: str | None = None
    timeout_seconds: float = 180.0
    max_output_tokens: int = 2048
    temperature: float = 0.1
    reasoning_enabled: bool = False
    allow_remote: bool = False

    def __post_init__(self) -> None:
        parsed = urlsplit(self.base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise LLMConfigurationError("LLM base_url must be an HTTP(S) URL")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise LLMConfigurationError(
                "LLM base_url must not contain credentials, a query, or a fragment"
            )
        if not self.allow_remote and parsed.hostname not in _LOCAL_HOSTS:
            raise LLMConfigurationError(
                "remote LLM endpoints require GROOT_LLM_ALLOW_REMOTE=1"
            )
        if parsed.hostname not in _LOCAL_HOSTS and parsed.scheme != "https":
            raise LLMConfigurationError("remote LLM endpoints must use HTTPS")
        if not self.model.strip():
            raise LLMConfigurationError("LLM model is required")
        if self.timeout_seconds <= 0:
            raise LLMConfigurationError("LLM timeout must be positive")
        if self.max_output_tokens <= 0:
            raise LLMConfigurationError("LLM max_output_tokens must be positive")
        if not 0.0 <= self.temperature <= 2.0:
            raise LLMConfigurationError("LLM temperature must be between 0 and 2")

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "LLMSettings":
        values = os.environ if environ is None else environ
        try:
            timeout_seconds = float(values.get("GROOT_LLM_TIMEOUT_SECONDS", "180"))
            max_output_tokens = int(values.get("GROOT_LLM_MAX_OUTPUT_TOKENS", "2048"))
            temperature = float(values.get("GROOT_LLM_TEMPERATURE", "0.1"))
        except ValueError as error:
            raise LLMConfigurationError(
                "LLM numeric environment values are invalid"
            ) from error
        return cls(
            base_url=values.get("GROOT_LLM_BASE_URL", DEFAULT_LLM_BASE_URL),
            model=values.get("GROOT_LLM_MODEL", DEFAULT_LLM_MODEL),
            api_key=values.get("GROOT_LLM_API_KEY") or None,
            timeout_seconds=timeout_seconds,
            max_output_tokens=max_output_tokens,
            temperature=temperature,
            reasoning_enabled=_environment_flag(
                values.get("GROOT_LLM_REASONING_ENABLED")
            ),
            allow_remote=_environment_flag(values.get("GROOT_LLM_ALLOW_REMOTE")),
        )


@dataclass(frozen=True)
class LLMMessage:
    role: str
    content: str

    def __post_init__(self) -> None:
        if self.role not in _MESSAGE_ROLES:
            raise ValueError(f"unsupported LLM message role: {self.role}")
        if not self.content.strip():
            raise ValueError("LLM message content is required")


@dataclass(frozen=True)
class LLMUsage:
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


@dataclass(frozen=True)
class LLMTimings:
    prompt_tokens_per_second: float
    completion_tokens_per_second: float


@dataclass(frozen=True)
class LLMCompletion:
    requested_model: str
    served_model: str
    content: str
    finish_reason: str | None
    response_sha256: str
    usage: LLMUsage | None
    timings: LLMTimings | None


@dataclass(frozen=True)
class StructuredProposal:
    data: Mapping[str, Any]
    completion: LLMCompletion


@dataclass(frozen=True)
class UntrustedTypeQLProposal:
    """A model proposal that has not passed any TypeDB activation gate."""

    query: str
    scope_id: str
    rationale: str
    evidence_locators: tuple[str, ...]
    causal_claim: str
    model: str
    served_model: str
    response_sha256: str
    usage: LLMUsage | None
    timings: LLMTimings | None


@dataclass(frozen=True)
class UntrustedHypothesis:
    statement_ko: str
    claim_status: str
    evidence_locators: tuple[str, ...]
    counterfactual_test_id: str | None


@dataclass(frozen=True)
class UntrustedRCAProposal:
    """Bounded RCA hypotheses that have no authority to conclude causality."""

    scope_id: str
    summary_ko: str
    dependency_interpretation: str
    hypotheses: tuple[UntrustedHypothesis, ...]
    model: str
    served_model: str
    response_sha256: str
    usage: LLMUsage | None
    timings: LLMTimings | None


@dataclass(frozen=True)
class UntrustedQueryIntent:
    """A catalog-selection proposal with no raw-query or execution capability."""

    cq_id: str
    rationale_ko: str
    model: str
    served_model: str
    response_sha256: str
    usage: LLMUsage | None
    timings: LLMTimings | None


class JSONTransport(Protocol):
    def post_json(
        self,
        url: str,
        headers: Mapping[str, str],
        payload: Mapping[str, Any],
        timeout_seconds: float,
    ) -> Mapping[str, Any]: ...


class UrllibJSONTransport:
    """Minimal transport that does not couple GROOT to a provider SDK."""

    def post_json(
        self,
        url: str,
        headers: Mapping[str, str],
        payload: Mapping[str, Any],
        timeout_seconds: float,
    ) -> Mapping[str, Any]:
        encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = Request(url, data=encoded, headers=dict(headers), method="POST")
        try:
            with urlopen(request, timeout=timeout_seconds) as response:  # noqa: S310
                body = response.read()
        except HTTPError as error:
            raise LLMTransportError(
                f"LLM endpoint returned HTTP {error.code}"
            ) from error
        except (URLError, TimeoutError, OSError) as error:
            raise LLMTransportError("LLM endpoint is unavailable") from error
        try:
            decoded = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise LLMTransportError("LLM endpoint returned invalid JSON") from error
        if not isinstance(decoded, dict):
            raise LLMTransportError("LLM endpoint response must be a JSON object")
        return decoded


TYPEQL_PROPOSAL_SCHEMA: Mapping[str, Any] = MappingProxyType(
    {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "additionalProperties": False,
        "required": [
            "query",
            "scope_id",
            "rationale",
            "evidence_locators",
            "causal_claim",
        ],
        "properties": {
            "query": {"type": "string", "minLength": 1},
            "scope_id": {"type": "string", "minLength": 1},
            "rationale": {"type": "string", "minLength": 1},
            "evidence_locators": {
                "type": "array",
                "items": {"type": "string", "minLength": 1},
                "uniqueItems": True,
            },
            "causal_claim": {"enum": ["none", "hypothesis"]},
        },
    }
)


RCA_PROPOSAL_SCHEMA: Mapping[str, Any] = MappingProxyType(
    {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "additionalProperties": False,
        "required": [
            "scope_id",
            "summary_ko",
            "dependency_interpretation",
            "hypotheses",
        ],
        "properties": {
            "scope_id": {"type": "string", "minLength": 1},
            "summary_ko": {"type": "string", "minLength": 1},
            "dependency_interpretation": {"const": "context-only"},
            "hypotheses": {
                "type": "array",
                "minItems": 1,
                "maxItems": 5,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": [
                        "statement_ko",
                        "claim_status",
                        "evidence_locators",
                        "counterfactual_test_id",
                    ],
                    "properties": {
                        "statement_ko": {"type": "string", "minLength": 1},
                        "claim_status": {"enum": ["hypothesis", "unresolved"]},
                        "evidence_locators": {
                            "type": "array",
                            "minItems": 1,
                            "items": {"type": "string", "minLength": 1},
                            "uniqueItems": True,
                        },
                        "counterfactual_test_id": {
                            "type": ["string", "null"]
                        },
                    },
                },
            },
        },
    }
)


QUERY_INTENT_SCHEMA: Mapping[str, Any] = MappingProxyType(
    {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "additionalProperties": False,
        "required": ["cq_id", "rationale_ko"],
        "properties": {
            "cq_id": {
                "enum": [f"CQ-{number:02d}" for number in range(1, 13)]
            },
            "rationale_ko": {"type": "string", "minLength": 1},
        },
    }
)


class OpenAICompatibleLLMClient:
    """Request structured proposals without granting execution authority."""

    def __init__(
        self,
        settings: LLMSettings,
        transport: JSONTransport | None = None,
    ) -> None:
        self.settings = settings
        self._transport = transport or UrllibJSONTransport()

    def complete(
        self,
        messages: Sequence[LLMMessage],
        *,
        response_format: Mapping[str, Any] | None = None,
    ) -> LLMCompletion:
        if not messages:
            raise ValueError("at least one LLM message is required")
        payload: dict[str, Any] = {
            "model": self.settings.model,
            "messages": [
                {"role": message.role, "content": message.content}
                for message in messages
            ],
            "temperature": self.settings.temperature,
            "max_tokens": self.settings.max_output_tokens,
            "stream": False,
            "chat_template_kwargs": {
                "enable_thinking": self.settings.reasoning_enabled
            },
        }
        if response_format is not None:
            payload["response_format"] = dict(response_format)
        headers = {"Content-Type": "application/json"}
        if self.settings.api_key:
            headers["Authorization"] = f"Bearer {self.settings.api_key}"
        endpoint = f"{self.settings.base_url.rstrip('/')}/chat/completions"
        response = self._transport.post_json(
            endpoint,
            headers,
            payload,
            self.settings.timeout_seconds,
        )
        return self._parse_completion(response)

    def propose_structured(
        self,
        messages: Sequence[LLMMessage],
        *,
        schema_name: str,
        schema: Mapping[str, Any],
    ) -> StructuredProposal:
        if not _SCHEMA_NAME.fullmatch(schema_name):
            raise ValueError("schema_name must be a safe identifier")
        normalized_schema = dict(schema)
        try:
            Draft202012Validator.check_schema(normalized_schema)
        except SchemaError as error:
            raise ValueError("response schema is invalid") from error
        completion = self.complete(
            messages,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": schema_name,
                    "strict": True,
                    "schema": normalized_schema,
                },
            },
        )
        try:
            data = json.loads(completion.content)
        except json.JSONDecodeError as error:
            raise LLMContractError("model response is not valid JSON") from error
        try:
            Draft202012Validator(normalized_schema).validate(data)
        except ValidationError as error:
            raise LLMContractError(
                "model response does not satisfy the required schema"
            ) from error
        if not isinstance(data, dict):
            raise LLMContractError("structured model response must be an object")
        return StructuredProposal(data, completion)

    def propose_typeql(
        self,
        *,
        objective: str,
        scope_id: str,
        available_evidence: Sequence[str],
    ) -> UntrustedTypeQLProposal:
        if not objective.strip() or not scope_id.strip():
            raise ValueError("objective and scope_id are required")
        evidence = tuple(dict.fromkeys(item.strip() for item in available_evidence))
        if not evidence or any(not item for item in evidence):
            raise ValueError("at least one non-empty evidence locator is required")
        system_message = LLMMessage(
            "system",
            "You propose analytical TypeQL but never execute or authorize it. "
            "Put read-only TypeQL only in the required JSON query field. Stay inside "
            "the supplied scope and cite only supplied evidence locators. A graph "
            "path is not causal proof; any causal statement must remain an explicit "
            "hypothesis. For this bounded profile, the available TypeDB schema is: "
            "entity material owns key attribute rid. Locate a material with `has rid`; "
            "the attribute `identifier` does not exist. Return exactly one TypeDB 3 "
            "match stage using this shape: `match $material isa material, has rid "
            "\"<approved identifier>\";`. Do not use `get`, `select`, `fetch`, or any "
            "stage after `match`. Do not omit `isa material`.",
        )
        user_message = LLMMessage(
            "user",
            json.dumps(
                {
                    "objective": objective,
                    "scope_id": scope_id,
                    "available_evidence": evidence,
                },
                ensure_ascii=False,
                sort_keys=True,
            ),
        )
        structured = self.propose_structured(
            (system_message, user_message),
            schema_name="groot_typeql_proposal",
            schema=TYPEQL_PROPOSAL_SCHEMA,
        )
        data = structured.data
        if data["scope_id"] != scope_id:
            raise LLMContractError("model changed the approved proposal scope")
        returned_evidence = tuple(data["evidence_locators"])
        unknown = set(returned_evidence).difference(evidence)
        if unknown:
            raise LLMContractError("model cited evidence outside the supplied set")
        return UntrustedTypeQLProposal(
            query=data["query"],
            scope_id=data["scope_id"],
            rationale=data["rationale"],
            evidence_locators=returned_evidence,
            causal_claim=data["causal_claim"],
            model=structured.completion.requested_model,
            served_model=structured.completion.served_model,
            response_sha256=structured.completion.response_sha256,
            usage=structured.completion.usage,
            timings=structured.completion.timings,
        )

    def propose_rca(
        self,
        *,
        objective: str,
        scope_id: str,
        available_evidence: Mapping[str, str],
        available_counterfactuals: Sequence[str],
    ) -> UntrustedRCAProposal:
        if not objective.strip() or not scope_id.strip():
            raise ValueError("objective and scope_id are required")
        evidence = {
            str(locator).strip(): str(summary).strip()
            for locator, summary in available_evidence.items()
        }
        if not evidence or any(not key or not value for key, value in evidence.items()):
            raise ValueError("non-empty evidence locators and summaries are required")
        counterfactuals = tuple(
            dict.fromkeys(item.strip() for item in available_counterfactuals)
        )
        if not counterfactuals or any(not item for item in counterfactuals):
            raise ValueError("at least one counterfactual test ID is required")

        system_message = LLMMessage(
            "system",
            "You propose bounded RCA hypotheses but never declare or authorize a root "
            "cause. Return Korean hypothesis text in the required JSON. Use only the "
            "supplied scope, evidence locators, and counterfactual IDs. Every claim "
            "status must remain hypothesis or unresolved. A graph dependency is "
            "context only and never causal proof. The Korean summary must explicitly "
            "use the words '가설' and '근거'.",
        )
        user_message = LLMMessage(
            "user",
            json.dumps(
                {
                    "objective": objective,
                    "scope_id": scope_id,
                    "available_evidence": evidence,
                    "available_counterfactuals": counterfactuals,
                },
                ensure_ascii=False,
                sort_keys=True,
            ),
        )
        structured = self.propose_structured(
            (system_message, user_message),
            schema_name="groot_rca_hypothesis_proposal",
            schema=RCA_PROPOSAL_SCHEMA,
        )
        data = structured.data
        if data["scope_id"] != scope_id:
            raise LLMContractError("model changed the approved RCA scope")

        hypotheses: list[UntrustedHypothesis] = []
        for item in data["hypotheses"]:
            cited = tuple(item["evidence_locators"])
            unknown_evidence = set(cited).difference(evidence)
            if unknown_evidence:
                raise LLMContractError("model cited evidence outside the supplied set")
            counterfactual_id = item["counterfactual_test_id"]
            if (
                counterfactual_id is not None
                and counterfactual_id not in counterfactuals
            ):
                raise LLMContractError(
                    "model cited a counterfactual outside the supplied set"
                )
            hypotheses.append(
                UntrustedHypothesis(
                    statement_ko=item["statement_ko"],
                    claim_status=item["claim_status"],
                    evidence_locators=cited,
                    counterfactual_test_id=counterfactual_id,
                )
            )
        return UntrustedRCAProposal(
            scope_id=data["scope_id"],
            summary_ko=data["summary_ko"],
            dependency_interpretation=data["dependency_interpretation"],
            hypotheses=tuple(hypotheses),
            model=structured.completion.requested_model,
            served_model=structured.completion.served_model,
            response_sha256=structured.completion.response_sha256,
            usage=structured.completion.usage,
            timings=structured.completion.timings,
        )

    def propose_query_intent(
        self,
        *,
        question: str,
        catalog_questions: Mapping[str, str],
    ) -> UntrustedQueryIntent:
        if not question.strip():
            raise ValueError("query question is required")
        allowed = {f"CQ-{number:02d}" for number in range(1, 13)}
        if set(catalog_questions) != allowed:
            raise ValueError("query intent requires the complete CQ-01 through CQ-12 catalog")
        if any(not str(value).strip() for value in catalog_questions.values()):
            raise ValueError("catalog questions must be non-empty")
        system_message = LLMMessage(
            "system",
            "Classify the user's question into exactly one supplied competency "
            "question ID. Never generate SQL, TypeQL, Cypher, code, parameters, or "
            "an action. You have no execution or authorization capability. Return "
            "only the required JSON fields. Explain the classification briefly in "
            "Korean. The selected ID remains an untrusted intent proposal and the "
            "application will enforce the catalog and parameter allowlists.",
        )
        user_message = LLMMessage(
            "user",
            json.dumps(
                {
                    "question": question,
                    "allowed_competency_questions": dict(catalog_questions),
                },
                ensure_ascii=False,
                sort_keys=True,
            ),
        )
        structured = self.propose_structured(
            (system_message, user_message),
            schema_name="groot_query_intent",
            schema=QUERY_INTENT_SCHEMA,
        )
        data = structured.data
        if data["cq_id"] not in catalog_questions:
            raise LLMContractError("model selected a competency question outside catalog")
        return UntrustedQueryIntent(
            cq_id=data["cq_id"],
            rationale_ko=data["rationale_ko"],
            model=structured.completion.requested_model,
            served_model=structured.completion.served_model,
            response_sha256=structured.completion.response_sha256,
            usage=structured.completion.usage,
            timings=structured.completion.timings,
        )

    def _parse_completion(self, response: Mapping[str, Any]) -> LLMCompletion:
        try:
            choices = response["choices"]
            choice = choices[0]
            content = choice["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise LLMContractError("LLM completion envelope is malformed") from error
        if not isinstance(content, str) or not content.strip():
            raise LLMContractError("LLM completion content must be a non-empty string")
        served_model = response.get("model", self.settings.model)
        if not isinstance(served_model, str) or not served_model.strip():
            raise LLMContractError("LLM completion model is invalid")
        finish_reason = choice.get("finish_reason")
        if finish_reason is not None and not isinstance(finish_reason, str):
            raise LLMContractError("LLM completion finish_reason is invalid")
        canonical = json.dumps(
            response, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        response_sha256 = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        usage = self._parse_usage(response.get("usage"))
        timings = self._parse_timings(response.get("timings"))
        return LLMCompletion(
            self.settings.model,
            served_model,
            content,
            finish_reason,
            response_sha256,
            usage,
            timings,
        )

    @staticmethod
    def _parse_usage(value: Any) -> LLMUsage | None:
        if value is None:
            return None
        if not isinstance(value, Mapping):
            raise LLMContractError("LLM completion usage is invalid")
        fields = ("prompt_tokens", "completion_tokens", "total_tokens")
        parsed = tuple(value.get(field) for field in fields)
        if any(not isinstance(item, int) or item < 0 for item in parsed):
            raise LLMContractError("LLM completion usage is invalid")
        return LLMUsage(*parsed)

    @staticmethod
    def _parse_timings(value: Any) -> LLMTimings | None:
        if value is None:
            return None
        if not isinstance(value, Mapping):
            raise LLMContractError("LLM completion timings are invalid")
        prompt_rate = value.get("prompt_per_second")
        completion_rate = value.get("predicted_per_second")
        if not isinstance(prompt_rate, (int, float)) or prompt_rate < 0:
            raise LLMContractError("LLM prompt timing is invalid")
        if not isinstance(completion_rate, (int, float)) or completion_rate < 0:
            raise LLMContractError("LLM completion timing is invalid")
        return LLMTimings(float(prompt_rate), float(completion_rate))
