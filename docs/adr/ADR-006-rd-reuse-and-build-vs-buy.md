# ADR-006: R&D contract reuse and build-vs-buy boundary

- **Status:** Accepted
- **Date:** 2026-08-05
- **Release:** v0.4.0

## Context

The R&D slice tests whether GROOT's identity, evidence, norm, authority, and replay
contracts generalize beyond S&OP. It also needs a credible platform comparison without
presenting public documentation or planning estimates as a vendor benchmark.

## Decision

CQ-11 reuses the existing contracts and adds only engineering-change, design-context,
and historical-condition concepts. The received item master grounds binder identity;
the warehouse reproduces historical measurements; the deterministic vector projection
retrieves the failure report; and TypeDB records the reviewed condition match.

The relation is explicitly `causal-conclusion=false` and
`unresolved-cross-design`. A targeted verification and external approval are required
before the proposed change. Document vectors remain disposable and reproducible from
the immutable received documents.

The build-vs-buy output is classified as an architecture assessment, not a benchmark.
Official Palantir documentation supports feature claims only. Commercial cost,
scenario fit, delivery effort, and performance remain unmeasured until a scoped quote
and like-for-like pilot exist. Numeric planning scores cannot establish a universal
winner.

## Consequences

- Five of five required governance contract families are reused; two R&D-specific
  capabilities are added.
- Cross-design evidence raises risk and testing priority but does not prove causality.
- Procurement decisions remain conditional on measured pilot and commercial evidence.
