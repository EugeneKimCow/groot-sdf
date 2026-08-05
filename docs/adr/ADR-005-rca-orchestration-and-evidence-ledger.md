# ADR-005: RCA orchestration and evidence ledger

- **Status:** Accepted
- **Date:** 2026-08-05
- **Release:** v0.3.0

## Context

The S&OP slice must use an LLM without allowing model output to become a query,
causal conclusion, policy decision, or action by implication. Operational quantities,
semantic meaning, graph context, and approval authority also have different owners.

## Decision

GROOT stores commitment, supply, production, shipment, and gap facts in PostgreSQL.
TypeDB stores deviation scope, plan lineage, hypotheses, reviewed causal assessments,
counterfactual identity, and evidence provenance. Neo4j remains derived dependency
context. The evidence ledger binds the locked scenario, model evaluation, reviewed
answers, counterfactual results, policy outcomes, and final authority state.

The local model returns only schema-validated, untrusted proposals. TypeQL proposals
must pass parse, schema, read-only, scope, and fixture gates. RCA proposals may cite
only supplied evidence and counterfactual IDs and may use only `hypothesis` or
`unresolved` claim status. Reviewed causal conclusions come from the locked,
replayable evaluation—not from the model response.

Corrective options are evaluated outside the LLM. An eligible option remains
`approval-required`; the v0.3 ledger records `not-yet-approved` and `executed=false`.

## Consequences

- A model failure blocks release evidence but cannot corrupt authoritative stores.
- Every reviewed causal claim is traceable to evidence and, when applicable, a
  counterfactual result.
- PostgreSQL and TypeDB can be deleted and reconstructed from release-bound inputs.
- The ledger is deterministic except for the explicitly captured live model evidence,
  which is itself content-addressed.
