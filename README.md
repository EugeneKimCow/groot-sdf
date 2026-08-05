# GROOT Semantic Decision Fabric

> **GROOT — Governed Reasoning, Ontology, Operations, and Traceability**

GROOT is an open portfolio project for building evidence-backed enterprise agents
over fragmented relational systems, office documents, Asset Administration Shells
(AAS), semantic graphs, graph analytics, and optimization models.

The flagship use case is **agentic S&OP root-cause analysis**. GROOT reconstructs
plan, decision, execution, and outcome lineage; generates causal hypotheses; tests
them against typed semantics, facts, norms, and counterfactual scenarios; and records
the resulting decision evidence.

## Architectural contract

| Concern | Authoritative component |
|---|---|
| Transactions, plans, inventory, measurements | PostgreSQL / warehouse |
| Supplier and asset digital-twin exchange | AAS repository |
| Canonical identity, scope, lineage, norms | TypeDB |
| Network algorithms and visualization | Neo4j derived projection |
| Document retrieval | Reproducible pgvector derived projection |
| Decisions, approvals, and action history | Evidence ledger |

TypeDB is the authoritative semantic control plane. Neo4j and the vector index are
disposable projections, not competing sources of truth.

## Current milestone

The v0.5 implementation adds a governed query and demonstration layer over the two
replayable synthetic vertical slices completed in v0.4:

- v0.3 reproduces a 400-module S&OP OTIF deviation in PostgreSQL, stores governed
  RCA meaning and provenance in TypeDB, evaluates bounded local-model proposals, and
  records a deterministic evidence ledger;
- v0.4 answers CQ-11 for an R&D binder change using received master/build/experiment
  data, warehouse aggregates, a reproducible document vector, and an explicitly
  non-causal cross-design condition match;
- v0.5 provides a fixed CQ-01 through CQ-12 catalog, allowlisted parameters, a
  governed CLI and local HTTP API, and reproducible pgvector retrieval;
- deterministic routing is the default, while the local LLM may propose only a
  catalog ID through a strict untrusted intent contract;
- two end-to-end demo flows cover S&OP RCA and R&D change risk with evidence,
  live-plane verification, and no autonomous authority;
- both slices preserve policy and human-authority boundaries;
- release manifests content-address every replay input and derived release artifact;
- the build-vs-buy assessment distinguishes measurements, official product
  documentation, estimates, and unrun evidence.

Implementation and local verification through v0.5 are complete. v0.4.0 is frozen by
a local tag; remote publication and the v0.5 release publication remain pending. All
scenarios remain synthetic; nothing here is a live supplier, plant, customer,
engineering, or vendor result. See [`v0.3.0`](docs/releases/v0.3.0.md),
[`v0.4.0`](docs/releases/v0.4.0.md), and [`v0.5.0`](docs/releases/v0.5.0.md).

## Quick start

Requirements:

- Python 3.12+
- Docker with Compose v2

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m unittest discover -s tests -v
make compose-check
make infra-up
make test-postgres
make test-typedb
make test-release
```

The default `python3` on a workstation may be newer than the project's development
baseline. Creating the environment explicitly with `python3.12` keeps local and CI
behavior aligned. See [`docs/PROJECT_PLAN.md`](docs/PROJECT_PLAN.md) for the phased
delivery plan and verification gates.

Start and verify the AAS repository and derived Neo4j projection:

```bash
make aas-up
make test-basyx
make neo4j-up
make test-neo4j
make projection-build
```

The integration tests upsert only the synthetic v0.2 AAS fixture. They do not load
live enterprise data. `projection-build` regenerates the committed projection solely
from the immutable AASX package and versioned mapping catalog.

Start and verify the semantic service:

```bash
make typedb-up
make test-typedb
make schema-load TYPEDB_DB=groot
make typedb-release-load
```

`make test-typedb` creates a uniquely named temporary database and deletes it after
the schema integration test. `make schema-load` recreates its target database, so use
an explicit database name and do not point it at data that must be retained.
`make typedb-release-load` recreates only `TYPEDB_REPLAY_DB`, whose default is
`groot_v0_4_replay`, and loads the AAS, v0.3, and v0.4 semantic projections in order.

## Governed v0.5 query demo

Prepare the synthetic operational, semantic, graph, and vector projections, then run
the catalog and both end-to-end flows:

```bash
make infra-up
make demo-prepare
make test-query
groot-query --live --cq CQ-11
groot-query --live --llm-route \
  --question "R&D 소재 변경이 과거 실패 조건을 다시 도입합니까?"
groot-demo --live
groot-query-api --live
```

The API accepts only a catalog ID or a natural-language question plus catalog-defined
allowlisted parameters. It exposes no raw SQL, TypeQL, Cypher, or action endpoint.
LLM routing is optional and never grants query-generation or operational authority.
See [`QUERY_API.md`](docs/query/QUERY_API.md) and the
[`v0.5 demo runbook`](docs/scenarios/V0_5_GOVERNED_QUERY_DEMO.md).

## Local LLM proposal service

The v0.3 foundation uses Docker Model Runner's host-side `llama.cpp` engine with
Metal and the pinned `Qwen3.5-35B-A3B` `Q5_K_M` artifact. `make llm-pull` creates a
local 64K-context serving artifact without changing the downloaded weights. The
application consumes an OpenAI-compatible endpoint, validates structured responses,
and represents generated TypeQL only as an untrusted proposal.

```bash
make llm-enable
make llm-pull
make llm-start
make test-llm
make llm-bench
make llm-eval
```

Model weights are local artifacts and are not committed. Generated TypeQL still must
pass parse, schema, read-only, scope, and fixture gates before activation. See
[`docs/llm/LOCAL_SERVING.md`](docs/llm/LOCAL_SERVING.md) and
[`ADR-004`](docs/adr/ADR-004-local-llm-serving.md).

## Locked scenarios and governed demonstrations

The first v0.3 development fixture locks a synthetic 400-module OTIF deviation caused
by an approved-supplier material delay. It includes exact product, plant, customer,
and period scope; plan lineage; supporting and refuting evidence; two counterfactuals;
an unresolved upstream claim; and deterministic rejection of an unqualified alternate
supplier. A SHA-256 replay manifest binds the input, ground truth, and received legacy
snapshot without modifying the legacy source files.

The v0.4 R&D scenario locks a historical-condition match across binder, solvent, and
high-temperature test conditions. Because the designs differ, it records no causal
conclusion and requires targeted verification plus human approval.

```bash
make test-scenario
make test-release
```

See [`V0_3_SOP_RCA.md`](docs/scenarios/V0_3_SOP_RCA.md) and
[`V0_4_RD_CHANGE_RISK.md`](docs/scenarios/V0_4_RD_CHANGE_RISK.md). The v0.5 demo data
and expected results are versioned, content-addressed synthetic artifacts rather than
new golden causal answers.

## Legacy synthetic source snapshot

The compact Lab0 source set from the predecessor `git-lges-2026` project is preserved
under [`sources/raw/legacy/git-lges-2026`](sources/raw/legacy/git-lges-2026). It
contains 26 CSV files and 5 evidence documents declared by an immutable manifest.
These are synthetic regression inputs, not live enterprise results.

`make test` verifies the received manifest digest, every source SHA-256, and declared
CSV row counts. Derived DuckDB snapshots and the larger untracked benchmark dataset
are intentionally excluded.

## Release line

- **v0.1 — Typed Semantic Core:** released.
- **v0.2 — AAS Interoperability:** released.
- **v0.3 — S&OP RCA Agent:** implemented and locally verified; publication pending.
- **v0.4 — R&D Agent and Build-vs-Buy:** locally tagged and verified; remote publication pending.
- **v0.5 — Governed Query and Demonstration:** implemented and locally verified; release publication pending.

## Project map

```text
groot-semantic-decision-fabric/
├── GROOT_MANIFESTO.md
├── PROJECT_CHARTER.md
├── compose.yaml
├── src/groot/                 # stable contracts and application code
├── typedb/schema/             # authoritative semantic schema
├── aas/                       # AAS mappings and packages (v0.2)
├── property-graph/            # derived graph projection (v0.2+)
├── llm/                       # model manifests and local evaluation evidence (v0.3+)
├── postgres/                  # operational schema (v0.3+)
├── evidence-ledger/           # replayable decision evidence (v0.3+)
├── vector-index/              # reproducible document projection (v0.4+)
├── evaluations/               # reuse and build-vs-buy packages (v0.4+)
├── demo/                      # versioned synthetic demonstration datasets and flows
├── queries/                   # fixed competency-query catalogs (v0.5+)
├── releases/                  # content-addressed release manifests
├── scenarios/                 # immutable-manifest replay inputs (v0.3+)
├── docs/llm/                  # local model-serving runbook (v0.3+)
├── docs/query/                # governed CLI/API contract (v0.5+)
├── docs/ontology/             # ontology engineering artifacts
├── docs/adr/                  # architecture decisions
└── tests/                     # regression and trust-boundary tests
```

## Non-negotiable invariants

- An unsigned norm can never be active.
- Generated detector queries must be parsed, schema-checked, and read-only before activation.
- High-volume facts remain in the warehouse; TypeDB owns identity, scope, lineage,
  rule versions, authority, and evidence links.
- Candidate document assertions are not facts until grounded and approved.
- Raw SQL, TypeQL, and Cypher are not accepted by the governed query interface.
- Agent proposals cannot bypass deterministic policy and authority checks.
- Every semantic change requires competency and regression tests.
