# ADR-008: Governed query catalog and bounded natural-language routing

- **Status:** Accepted
- **Date:** 2026-08-05
- **Release:** v0.5.0

## Context

Users need to query GROOT in Korean without granting an LLM arbitrary SQL, TypeQL,
Cypher, scope, or execution authority. Answers must retain evidence, time, causal
status, and approval boundaries across multiple data planes.

## Decision

CQ-01 through CQ-12 form the complete v0.5 query catalog. Each entry has a fixed
handler, declared data planes, content-addressed evidence, and allowlisted string
parameters. The CLI and API accept only a CQ ID or a natural-language question plus
those parameters. They never accept raw database statements.

Deterministic keyword routing is the default. Optional local-LLM routing returns only
a CQ ID and Korean rationale through strict JSON Schema. It cannot return a query or
parameters. The selection remains an `untrusted-intent-proposal`; the application
performs a second catalog lookup, binds allowlisted defaults, executes predefined
read-only handlers, and verifies configured live planes.

Every response includes source SHA-256 values, logical time, causal classification,
authority status, live verification details, and a response fingerprint. No catalog
answer permits autonomous execution.

## Consequences

- Natural language improves discovery without expanding query or action authority.
- Adding a new intent requires a competency question, handler, parameter contract,
  evidence artifacts, negative tests, and a catalog version bump.
- General ad hoc analytics remain deferred until an equivalent parse, schema, scope,
  fixture, and policy boundary is defined.
