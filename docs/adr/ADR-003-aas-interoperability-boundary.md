# ADR-003 — AAS Interoperability and Projection Boundary

- **Status:** Accepted for v0.2
- **Date:** 2026-08-05

## Context

GROOT must exchange supplier and asset information without turning an AAS package,
an external semantic identifier, or a graph path into an automatically trusted fact.
The AAS repository owns received AAS documents. TypeDB owns governed enterprise
meaning and provenance, while Neo4j remains a disposable analytical projection.

## Decision

1. The supported metamodel and AASX package format are IDTA 3.2.0. The normative JSON
   Schema is vendored unchanged from the signed `v3.2.0` upstream release and verified
   by SHA-256 before use.
2. The selected content profile is IDTA 02003 Technical Data 2.0.1. v0.2 supports
   Properties inside this profile and requires every candidate Property to carry an
   external semantic ID.
3. Eclipse BaSyx `2.0.0-milestone-15` is the AAS Environment implementation. The
   trusted client validates packages offline before idempotently storing shells and
   submodels through the repository API.
4. The original JSON/AASX package hash, serialized environment hash, package member,
   submodel ID, submodel semantic ID, element path, mapping version, and assertion
   status remain queryable provenance.
5. A versioned mapping catalog resolves canonical identity and known Property semantic
   IDs. Results are `approved`, `unresolved`, or `stale`. Only approved assertions with
   resolved canonical identity may create `grounded-technical-assertion` relations.
6. Every Neo4j node and edge carries source-snapshot, mapping, and projection versions.
   Rebuilding deletes only the named projection version and recreates it from the
   authoritative package and mapping. A dependency edge has `reviewedCausal=false`
   unless a separate reviewed causal assessment exists.

## Consequences

- Validation and mapping run without network access after the pinned schema is
  vendored.
- Unknown supplier semantics remain visible for review instead of disappearing or
  becoming facts.
- BaSyx state can be reconstructed from the immutable fixture; TypeDB and Neo4j do
  not become alternative stores for the received AAS document.
- Supporting additional metamodels or submodel templates requires a new profile,
  fixtures, mappings, and regression evidence.
- A graph path is evidence of dependency only; causal promotion remains outside the
  projection builder.
