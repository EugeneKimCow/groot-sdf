# Initial Competency Questions

These questions define the first ontology contract. CQ-01, CQ-06, and CQ-07 now have
locked v0.2 answers in `tests/gold/v0.2.0-competency-answers.json`; the remaining
answers arrive with their scenario releases. Changing a locked expected answer
requires an ADR and version bump.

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
