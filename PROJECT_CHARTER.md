# Project Charter

## Mission

Build and falsifiably evaluate an in-house Semantic Decision Fabric that enables AI
agents to perform evidence-backed S&OP root-cause analysis and R&D engineering
impact analysis across heterogeneous enterprise and supply-chain data.

## Primary outcome

Given an S&OP deviation, GROOT shall:

1. identify the affected products, customers, plants, and periods;
2. reconstruct plan, decision, execution, and outcome lineage;
3. generate explicit causal hypotheses rather than free-form conclusions;
4. validate hypotheses against typed relations, facts, norms, documents, and AAS;
5. run counterfactual scenarios for material hypotheses;
6. distinguish proximate, contributing, and root causes;
7. propose only policy-valid corrective options; and
8. produce a replayable decision record with evidence and authority.

## Research hypotheses

- **H1 — Semantic identity:** SQL-only analysis silently loses scope when source IDs disagree.
- **H2 — Typed guardrails:** TypeDB rejects invalid role players and unsafe action candidates.
- **H3 — AAS interoperability:** AAS reduces bespoke supplier and asset integration work.
- **H4 — Probabilistic context:** documents reveal material context absent from structured facts.
- **H5 — Analytical projection:** property-graph algorithms expose structural supply risk.
- **H6 — Counterfactual value:** removing a true cause changes the modeled outcome materially.
- **H7 — Evidence:** a decision can be reproduced from immutable input and norm references.
- **H8 — Build vs buy:** an in-house fabric is viable under explicitly stated capability conditions.

## Non-goals

- Replacing a production APS, ERP, PLM, MES, QMS, or Palantir deployment.
- Claiming causal certainty from graph paths or LLM explanations alone.
- Permitting autonomous production, shipment, or norm-changing actions.
- Loading high-volume measurements into TypeDB.
- Treating AAS, Neo4j, or a vector store as a second semantic source of truth.
- Reporting mocked or synthetic outcomes as live enterprise results.

## Release gates

### v0.1 — Typed Semantic Core

- schema loads and commits in TypeDB 3.x;
- canonical identity and n-ary qualification are queryable;
- recursive plan lineage is executable;
- invalid data is rejected;
- unsigned norm activation is impossible;
- generated-query activation requires parse, schema, and read-only gates.

### v0.2 — AAS Interoperability

- AASX/JSON fixtures pass metamodel and selected submodel checks;
- external semantic IDs are mapped or explicitly unresolved;
- TypeDB assertions retain AAS package, submodel, and mapping provenance;
- graph projections carry source snapshot and mapping versions.

### v0.3 — S&OP RCA

- affected-scope precision and recall are measured against a locked scenario;
- every causal claim has supporting or refuting evidence;
- counterfactual results are recorded;
- policy-invalid but numerically attractive options are rejected;
- the final decision is replayable from the same snapshot.

### v0.4 — R&D and Build-vs-Buy

- the R&D change-risk scenario reuses the same semantic and evidence contracts;
- the Palantir comparison is a scoped architecture/TCO assessment, not an unrun benchmark;
- a tagged public release includes reproducible commands and evidence.
