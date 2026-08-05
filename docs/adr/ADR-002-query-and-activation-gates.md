# ADR-002 — Generated Query and Norm Activation Gates

- **Status:** Accepted for v0.1
- **Date:** 2026-08-05

## Context

GROOT permits agents to propose analytical TypeQL, but a language model is not an
authority boundary and must not decide whether its own query is safe. Likewise, a
stored norm's status string alone is not sufficient evidence that the norm was
authorized and signed.

The v0.1 release requires generated queries to pass parse, schema, scope, fixture, and
read-only gates, and requires unsigned norm activation to be impossible through the
trusted application path.

## Decision

Generated TypeQL is governed as follows:

1. The TypeDB 3.11 server analyzes the query without executing it. Analysis failure is
   treated conservatively as both parse and schema-check failure.
2. Any `insert`, `put`, `update`, or `delete` pipeline stage makes the query ineligible
   for activation. Schema queries are also rejected by the read-transaction analysis
   path.
3. Scope approval and fixture approval are produced outside the language model and
   are bound to the exact UTF-8 query bytes by SHA-256. An approval cannot be reused
   after any query modification.
4. A query is safe for activation only when every gate passes. Validation never
   executes the candidate query.

Norm activation is governed as follows:

1. The trusted repository accepts only an approved `NormRecord` and requires a
   non-empty signature, a timezone-aware signing time, and an existing authority.
2. It atomically changes the stored status from `approved` to `active` and creates the
   corresponding `norm-signature` relation.
3. Re-activation and activation of a missing norm version or authority fail closed.
4. Agent-generated TypeQL remains read-only and cannot call this write path directly.

## Consequences

- Parse and schema safety rely on the same pinned TypeDB version used for execution.
- Scope and fixture systems must retain their query digest as evidence.
- Whitespace changes produce a new digest and require new approvals by design.
- Application code must use `NormActivationRepository`; direct norm-status writes are
  outside the trusted contract.
- Future SQL or other query languages require equivalent language-specific analyzers
  and cannot inherit a TypeQL approval.
