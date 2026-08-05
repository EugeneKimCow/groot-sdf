# ADR-001 — Storage Authority and Projection Boundaries

- **Status:** Accepted for scaffold
- **Date:** 2026-08-04

## Context

GROOT integrates relational facts, office documents, AAS digital twins, typed
semantics, property-graph algorithms, vector retrieval, and decision evidence. Copying
all data into every engine would create conflicting sources of truth and untraceable
drift.

## Decision

- PostgreSQL and the warehouse retain operational facts and high-volume measurements.
- An AAS repository retains received AAS documents and submodels.
- TypeDB owns canonical identity, semantic scope, lineage, norm versions, authority,
  and links to evidence.
- Neo4j stores a versioned, reproducible analytics projection.
- The vector index stores a reproducible document-retrieval projection.
- The evidence ledger retains immutable references to inputs, executions, approvals,
  and actions.

Every derived projection records its source snapshot, mapping version, generation time,
and content hash.

## Consequences

- Cross-store questions require a semantic query planner.
- TypeDB is evaluated for semantic correctness rather than as a universal data store.
- Projection freshness must be observable.
- AAS-to-GROOT mapping is an explicit governed asset.
- Local development has more infrastructure components, but each has a falsifiable role.
