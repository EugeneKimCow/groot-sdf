# GROOT Project Plan

- **Status:** Active
- **Started:** 2026-08-04
- **Current release candidate:** v0.5.0 — governed query and demonstration
- **Implementation status:** v0.4.0 locally tagged; v0.5.0 complete and locally
  verified; remote publication pending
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

- establish a local, provider-neutral LLM serving baseline with pinned model
  provenance, structured proposal contracts, and deterministic safety boundaries;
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

Delivered baseline:

- locked synthetic scenario and golden answers for CQ-02–CQ-10 and CQ-12;
- four-of-four live local-model release gates passed against TypeDB 3;
- deterministic PostgreSQL operational snapshot and replay fingerprint;
- TypeDB scope, lineage, reviewed causality, counterfactual, and evidence projection;
- deterministic evidence ledger with explicit untrusted model proposal provenance;
- policy-invalid substitution rejected and eligible remediation left unapproved and
  unexecuted.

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

Delivered baseline:

- locked CQ-11 replay over the received legacy snapshot;
- exact historical warehouse aggregate and document retrieval reproduction;
- TypeDB historical-condition matches explicitly marked non-causal and unresolved
  across designs;
- all five required governance contract families reused;
- content-addressed v0.4 release package chained to v0.3;
- conditional build-vs-buy assessment with official capability sources and no
  unsupported price, benchmark, or universal-winner claim.

## Phase 5 — v0.5 governed query and demonstration

**Goal:** Turn the locked competency answers into a safe, evidence-bearing query
surface and demonstrate the complete S&OP and R&D paths over reproducible projections.

Work packages:

- expand the explicitly synthetic planning and engineering demonstration dataset;
- replace the provisional in-memory document projection with reproducible pgvector;
- bind CQ-01 through CQ-12 to fixed handlers, planes, evidence, and allowlisted values;
- expose the catalog through a CLI and a loopback-by-default HTTP API;
- constrain natural-language routing to selection of one catalog ID only;
- execute S&OP RCA and R&D change-risk end-to-end flows against live data planes.

Exit criteria:

- every CQ executes through the governed service without accepting raw database text;
- PostgreSQL, TypeDB, Neo4j, and pgvector live checks are exercised collectively;
- rebuilding each derived projection yields its declared fingerprint;
- both flows reproduce their committed expected results offline and pass live;
- LLM intent routing passes the committed evaluation without gaining parameter,
  query-generation, action, or approval authority.

Delivered baseline:

- six plan versions, four planning cases, and three engineering cases in a
  content-addressed synthetic dataset;
- pgvector 0.8.2 with a deterministic 16-dimensional local embedding projection;
- a complete CQ-01–CQ-12 catalog and strict catalog/parameter validation;
- `groot-query`, `groot-query-api`, and `groot-demo` operator surfaces;
- four-of-four live Qwen intent-routing gates and deterministic routing by default;
- two replayable evidence-rich flows with no causal or autonomous promotion.

## Immediate backlog

The v0.2 work packages are complete:

1. [x] Pin AAS metamodel, AASX, Technical Data, and BaSyx versions.
2. [x] Validate immutable JSON/AASX fixtures offline and through BaSyx.
3. [x] Preserve package, submodel, semantic-ID, mapping, and hash provenance.
4. [x] Fail closed for stale, unknown, or identity-unresolved assertions.
5. [x] Rebuild the Neo4j projection deterministically from authoritative inputs.
6. [x] Lock and execute CQ-01, CQ-06, and CQ-07 answers.
7. [x] Run unit, TypeDB, BaSyx, and Neo4j gates in CI.

The v0.3 work packages are complete:

1. [x] Select Docker Model Runner with host-side `llama.cpp` and Metal for local serving.
2. [x] Pin Qwen3.5-35B-A3B `Q5_K_M` as the initial proposal model.
3. [x] Add a provider-neutral OpenAI-compatible client and structured response validation.
4. [x] Keep generated TypeQL untrusted and outside all activation gates.
5. [x] Run and record a live structured-proposal smoke benchmark on the M5 Max baseline.
6. [x] Lock the synthetic S&OP scenario and ground-truth RCA evaluation set.
7. [x] Complete the model evaluation across TypeQL, evidence, Korean, and latency gates.
8. [x] Reproduce operational facts in PostgreSQL and reviewed RCA meaning in TypeDB.
9. [x] Record a deterministic evidence ledger with policy and authority outcomes.
10. [x] Bind all v0.3 release inputs and outputs by SHA-256.

The v0.4 work packages are complete:

1. [x] Lock CQ-11 against the received R&D source snapshot.
2. [x] Reproduce historic material identity, build, experiment, and warehouse outcomes.
3. [x] Build and verify the deterministic document-vector projection.
4. [x] Store the reviewed condition match in TypeDB without a causal promotion.
5. [x] Reuse identity, evidence, norm, authority, and immutable replay contracts.
6. [x] Publish a source-backed, conditional build-vs-buy assessment.
7. [x] Bind v0.4 artifacts to a release manifest chained to v0.3.

The v0.5 work packages are complete:

1. [x] Expand the synthetic multi-plan S&OP and R&D demonstration dataset.
2. [x] Add and verify the reproducible pgvector derived projection.
3. [x] Bind all 12 competency questions to fixed handlers and allowlisted scope.
4. [x] Add governed CLI and local HTTP API surfaces.
5. [x] Keep natural-language and LLM routing inside a catalog-only intent boundary.
6. [x] Execute live PostgreSQL, TypeDB, Neo4j, and pgvector verification.
7. [x] Reproduce the S&OP RCA and R&D change-risk demonstration flows.
8. [x] Bind the v0.5 inputs, schemas, expected results, and evaluation by SHA-256.

The v0.3 scenario is `SOP-2026-W29-SUPPLIER-DELAY`. Its replay manifest binds
the synthetic input, immutable legacy-source manifest, and locked RCA evaluation by
SHA-256. Deterministic regression tests reproduce the 400-module deviation, eliminate
it by removing the approved-supplier delay, score affected scope, reject graph-only
causal claims, and reject the numerically sufficient but unqualified alternative.

The v0.4 scenario is `RND-2026-014-H2-REINTRODUCTION`. It reproduces a historical
failure-condition match but deliberately leaves cross-design causality unresolved.

The v0.5 demonstration adds `SOP-RCA-END-TO-END` and
`RD-CHANGE-RISK-END-TO-END`. These orchestrate existing reviewed answers and new
unreviewed synthetic cases; they do not modify the locked golden root causes.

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
- claiming live-enterprise performance from synthetic scenarios;
- arbitrary LLM-generated SQL, TypeQL, or Cypher in the governed query API;
- production authentication, TLS termination, rate limiting, and multi-tenant policy;
- ingesting live enterprise data before source-specific governance is approved;
- publishing local v0.4.0 and v0.5.0 release state to GitHub until explicitly requested.
