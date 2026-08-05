# GROOT Project Plan

- **Status:** Active
- **Started:** 2026-08-04
- **Current release:** v0.2 — AAS Interoperability release candidate
- **Primary scenario:** Evidence-backed S&OP root-cause analysis

This document turns the mission and release gates in `PROJECT_CHARTER.md` into an
execution plan. The charter defines why GROOT exists and what must be true; this plan
defines the order of work, deliverables, and verification required to get there.

## Working principles

1. Build a narrow, replayable vertical slice before broadening the ontology or agent set.
2. Keep operational facts in PostgreSQL, received AAS documents in the AAS repository,
   and governed semantic meaning and provenance in TypeDB.
3. Treat Neo4j and vector indexes as reproducible projections only.
4. Separate hypotheses from causal conclusions. A graph path is supporting context,
   not causal proof.
5. Make every implementation change with regression tests and every semantic change
   against competency questions and negative cases.
6. Keep consequential actions behind deterministic policy and authority validation.

## Phase 0 — Reproducible development baseline

**Goal:** Every contributor can run the same checks from an isolated Python 3.12
environment before any service state or scenario data is introduced.

Deliverables:

- local `.venv` created explicitly with Python 3.12;
- package installed in editable mode from `pyproject.toml`;
- unit tests and Compose configuration validation passing;
- local environment values derived from `.env.example` when infrastructure is started;
- one documented command path for bringing services up and down.

Verification:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m unittest discover -s tests -v
docker compose config --quiet
```

Exit criteria:

- Python reports 3.12.x from `.venv`;
- all repository tests pass;
- Compose configuration resolves without starting containers.

## Phase 1 — v0.1 Typed Semantic Core

**Goal:** Prove the semantic and governance contracts against a real TypeDB 3.x
instance, not only through source-text assertions.

Work packages:

1. **Schema loading:** deterministically load the core and norm/evidence schemas into
   an empty, versioned test database.
2. **Fixture gates:** introduce minimal valid and invalid fixtures without changing
   locked expected answers to make tests pass.
3. **Identity and qualification:** execute canonical identity and n-ary qualification
   queries, including temporal and scope boundaries.
4. **Lineage:** execute recursive plan lineage and verify version ancestry.
5. **Norm lifecycle:** reject unsigned, unapproved, or expired authorization paths.
6. **Generated-query safety:** require parse, schema, scope, fixture, and read-only
   gates before a generated query may be activated.

Exit criteria:

- all v0.1 release gates in `PROJECT_CHARTER.md` run as executable tests;
- schema loading into a fresh database is reproducible;
- negative competency cases fail safely;
- CI can run unit tests and clearly separates tests requiring local infrastructure.

Current source baseline:

- the predecessor Lab0 synthetic snapshot is preserved under
  `sources/raw/legacy/git-lges-2026` as 31 immutable, manifest-verified inputs;
- derived DuckDB files and the larger untracked benchmark snapshot are not source
  fixtures and remain excluded;
- warehouse measurements remain warehouse-owned and must not be copied into TypeDB.

## Phase 2 — v0.2 AAS Interoperability

**Goal:** Ingest a small, standards-based supplier/asset package while preserving
package, submodel, semantic-ID, mapping-version, and content-hash provenance.

Work packages:

- select and document the supported AAS metamodel and submodel versions;
- introduce immutable AASX/JSON fixtures and validation tests;
- implement explicit AAS-to-GROOT mappings with unresolved states;
- project only governed assertions into TypeDB;
- build a reproducible Neo4j projection tagged with source and mapping versions.

Exit criteria:

- CQ-01, CQ-06, and CQ-07 have locked fixtures and executable answers;
- stale or unresolved AAS assertions cannot silently become approved facts;
- deleting and rebuilding a projection yields the same content for the same inputs.

Delivered baseline:

- AAS metamodel and AASX package format IDTA 3.2.0 are pinned with an offline
  normative JSON Schema;
- IDTA 02003 Technical Data 2.0.1 is the selected submodel profile;
- Eclipse BaSyx 2.0.0-milestone-15 stores and returns the validated environment;
- JSON and deterministic AASX fixtures are byte-locked by SHA-256 manifests;
- mappings emit `approved`, `unresolved`, or `stale` states and only approved,
  identity-grounded assertions enter the TypeDB fact relation;
- the Neo4j projection includes source, mapping, and projection versions on every
  record and produces an identical fingerprint after deletion and rebuild;
- locked CQ-01, CQ-06, and CQ-07 answers execute without treating a graph path as
  causal proof.

## Phase 3 — v0.3 S&OP RCA vertical slice

**Goal:** Produce one replayable S&OP root-cause assessment from a locked synthetic
scenario, with explicit supporting, refuting, and counterfactual evidence.

Work packages:

- define the deviation, affected scope, and ground-truth evaluation set;
- reconstruct plan, decision, execution, and outcome lineage;
- generate bounded causal hypotheses;
- retrieve structured, document, AAS, norm, and graph evidence by provenance;
- execute counterfactual tests for material hypotheses;
- reject policy-invalid corrective options outside the language model;
- record the final assessment and approval trail in the evidence ledger.

Exit criteria:

- CQ-02 through CQ-10 and CQ-12 are executable;
- affected-scope precision and recall are reported against locked expectations;
- every causal conclusion has explicit evidence and a recorded test result;
- the decision can be replayed from immutable input, norm, mapping, and model versions.

## Phase 4 — v0.4 R&D reuse and build-vs-buy assessment

**Goal:** Test whether the same contracts generalize to engineering change risk and
state the conditions under which GROOT is preferable to buying a platform.

Work packages:

- implement the CQ-11 material-change scenario without creating a parallel semantic core;
- measure reuse of identity, evidence, norm, authority, and replay contracts;
- document capability, operating-cost, delivery-risk, and governance assumptions;
- publish a tagged, reproducible evaluation package.

Exit criteria:

- the R&D scenario reuses the governed contracts established by the S&OP slice;
- comparisons distinguish measured results from estimates and unrun benchmarks;
- the release can be reproduced from documented commands and immutable fixtures.

## Immediate backlog

The v0.2 work packages are complete:

1. [x] Pin AAS metamodel, AASX, Technical Data, and BaSyx versions.
2. [x] Validate immutable JSON/AASX fixtures offline and through BaSyx.
3. [x] Preserve package, submodel, semantic-ID, mapping, and hash provenance.
4. [x] Fail closed for stale, unknown, or identity-unresolved assertions.
5. [x] Rebuild the Neo4j projection deterministically from authoritative inputs.
6. [x] Lock and execute CQ-01, CQ-06, and CQ-07 answers.
7. [x] Run unit, TypeDB, BaSyx, and Neo4j gates in CI.

## Definition of done

A work item is done only when:

- its behavior and failure modes are covered by regression tests;
- provenance and authority boundaries remain explicit;
- relevant competency questions pass without editing golden answers for convenience;
- setup or operator-facing changes are documented;
- no generated query or consequential action bypasses its required gates.

## Deferred until justified by the vertical slice

- broad ontology expansion unrelated to a competency question;
- production-scale streaming or sensor ingestion;
- autonomous operational actions;
- tuning Neo4j or vector retrieval before reproducible source mappings exist;
- claiming live-enterprise performance from synthetic scenarios.
