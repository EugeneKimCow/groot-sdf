"""Bounded LLM intent selection for the fixed governed query catalog."""

from __future__ import annotations

from typing import Any, Mapping

from groot.llm import LLMSettings, OpenAICompatibleLLMClient
from groot.query_catalog import QueryCatalog


class LLMQueryIntentResolver:
    def __init__(
        self,
        client: OpenAICompatibleLLMClient,
        catalog: QueryCatalog,
    ) -> None:
        self.client = client
        self.catalog = catalog

    def resolve(self, question: str) -> Mapping[str, Any]:
        proposal = self.client.propose_query_intent(
            question=question,
            catalog_questions={
                cq_id: entry.question_ko
                for cq_id, entry in self.catalog.entries.items()
            },
        )
        # The catalog lookup is a second explicit boundary even though the response
        # schema already restricts the model to CQ-01 through CQ-12.
        self.catalog.get(proposal.cq_id)
        return {
            "cqId": proposal.cq_id,
            "mode": "llm-bounded-intent",
            "trustStatus": "untrusted-intent-proposal",
            "rationaleKo": proposal.rationale_ko,
            "requestedModel": proposal.model,
            "servedModel": proposal.served_model,
            "responseSha256": proposal.response_sha256,
        }


def build_local_llm_intent_resolver(catalog: QueryCatalog) -> LLMQueryIntentResolver:
    return LLMQueryIntentResolver(
        OpenAICompatibleLLMClient(LLMSettings.from_env()), catalog
    )
