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
| Document retrieval | Regenerable vector index |
| Decisions, approvals, and action history | Evidence ledger |

TypeDB is the authoritative semantic control plane. Neo4j and the vector index are
disposable projections, not competing sources of truth.

## Current milestone

The v0.2 release candidate adds AAS interoperability to the v0.1 semantic core:

- IDTA AAS metamodel and AASX 3.2.0 offline validation;
- the IDTA 02003 Technical Data 2.0.1 profile;
- Eclipse BaSyx 2.0.0-milestone-15 repository round trips;
- versioned AAS-to-GROOT identity and technical-property mappings;
- explicit `approved`, `unresolved`, and `stale` assertion states;
- TypeDB package, submodel, semantic-ID, mapping, and hash provenance;
- a reproducible Neo4j projection that never promotes a dependency path to causal proof;
- locked, executable CQ-01, CQ-06, and CQ-07 answers.

No S&OP result in this milestone is a live result. Scenario data and agents arrive in
later releases.

Release evidence and explicit exclusions are recorded in
[`docs/releases/v0.2.0.md`](docs/releases/v0.2.0.md).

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
```

`make test-typedb` creates a uniquely named temporary database and deletes it after
the schema integration test. `make schema-load` recreates its target database, so use
an explicit database name and do not point it at data that must be retained.

## Legacy synthetic source snapshot

The compact Lab0 source set from the predecessor `git-lges-2026` project is preserved
under [`sources/raw/legacy/git-lges-2026`](sources/raw/legacy/git-lges-2026). It
contains 26 CSV files and 5 evidence documents declared by an immutable manifest.
These are synthetic regression inputs, not live enterprise results.

`make test` verifies the received manifest digest, every source SHA-256, and declared
CSV row counts. Derived DuckDB snapshots and the larger untracked benchmark dataset
are intentionally excluded.

## Planned releases

- **v0.1 — Typed Semantic Core:** TypeDB schema, constraints, functions, invalid-data tests.
- **v0.2 — AAS Interoperability:** BaSyx, AASX/JSON, IDTA Technical Data, governed mapping.
- **v0.3 — S&OP RCA Agent:** deviation scope, causal hypotheses, counterfactual tests, evidence.
- **v0.4 — R&D Agent and Build-vs-Buy:** engineering change risk and Palantir comparison.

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
- Agent proposals cannot bypass deterministic policy and authority checks.
- Every semantic change requires competency and regression tests.
