# Initial Competency Questions

These questions define the first ontology contract. CQ-01, CQ-06, and CQ-07 have
locked v0.2 answers in `tests/gold/v0.2.0-competency-answers.json`. CQ-02 through
CQ-05, CQ-08 through CQ-10, and CQ-12 have a locked synthetic v0.3 baseline in
`tests/gold/v0.3.0-sop-rca-evaluation.json`. CQ-11 has a locked synthetic v0.4
answer in `tests/gold/v0.4.0-rd-change-risk.json`.
Changing a locked expected answer requires an ADR and version bump.

The v0.5 catalog in `queries/v0.5.0/catalog.json` binds every question below to a
fixed application handler, required evidence planes, evidence artifacts, defaults,
and allowlisted parameter values. The governed interface selects these handlers; it
does not accept raw SQL, TypeQL, Cypher, or write/action requests.

| ID | Question | Required planes |
|---|---|---|
| CQ-01 | Which PLM material, ERP item, QMS code, document mention, and AAS asset identify the same material? | TypeDB, mapping |
| CQ-02 | Which products, plants, customers, and periods are affected by a delayed supplier material? | TypeDB, SQL |
| CQ-03 | Is an alternative material qualified for this supplier, plant, product family, customer context, and time? | TypeDB, norm |
| CQ-04 | Which plan version and assumptions were active when the customer commitment was made? | TypeDB, evidence |
| CQ-05 | Which later plan versions descend from the original plan? | TypeDB function |
| CQ-06 | Which AAS package, submodel, semantic ID, and mapping version support a technical-property assertion? | AAS, TypeDB, evidence |
| CQ-07 | Is a supply-risk path merely a dependency or a reviewed causal claim? | TypeDB, Neo4j |
| CQ-08 | Does removing the supplier delay eliminate the service-level deviation in the counterfactual model? | SQL, solver, evidence |
| CQ-09 | Which numerically attractive corrective options are prohibited by qualification or customer policy? | solver, TypeDB norm |
| CQ-10 | Can the final decision be replayed from the same source snapshots, norm versions, and model inputs? | evidence ledger |
| CQ-11 | Does an R&D material change reintroduce a historical failure condition? | TypeDB, vector, warehouse |
| CQ-12 | Which claims remain unresolved and therefore require human review? | all planes |

## Negative competency questions

- An unsigned norm must not be returned as active.
- An expired qualification must not authorize a substitute.
- A stale AAS technical-property value must not silently override an approved internal specification.
- A Neo4j path must not be labeled a root cause without an explicit causal assessment.
- An LLM-generated write query must not execute through the read-only query path.
- An API request containing raw SQL, TypeQL, or Cypher must fail closed before any
  data-plane connection is used.
- A historical condition match across different designs must not be promoted to a
  causal conclusion or an autonomous engineering change.
