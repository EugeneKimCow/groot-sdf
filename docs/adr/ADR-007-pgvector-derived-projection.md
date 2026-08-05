# ADR-007: pgvector as a derived document projection

- **Status:** Accepted
- **Date:** 2026-08-05
- **Release:** v0.5.0

## Context

v0.4 proved deterministic document retrieval with a small in-memory sparse vector.
The query milestone needs a real vector product without creating another source of
truth or introducing a separate operational platform prematurely.

## Decision

GROOT uses pgvector 0.8.2 on PostgreSQL 16. The Docker image is pinned to
`pgvector/pgvector:0.8.2-pg16-bookworm`. The existing normalized 16-dimensional
domain vector is stored in a `vector(16)` column and searched using cosine distance.
An HNSW index is present for product-path validation, although the five-document
fixture remains small enough for exact search.

The vector table stores projection version, projection fingerprint, source manifest
SHA-256, document locator, and document SHA-256. It never owns document content or
reviewed semantic meaning. Deleting and rebuilding the projection from the immutable
received documents must reproduce the same fingerprint and top result.

## Consequences

- PostgreSQL remains the only additional runtime product; no standalone vector
  service is required for this scope.
- Float32 score rounding may differ slightly from Python float calculations, while
  ranking and bounded tolerance must remain identical.
- A future embedding model can replace the narrow sparse vector only through a new
  projection version and evaluation package.
