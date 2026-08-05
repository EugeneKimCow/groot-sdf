# v0.5 Governed Query demo

The synthetic `GROOT-DEMO-V0.5` dataset adds six plan versions, four S&OP planning
cases, and three R&D change cases. Only the v0.3 supplier-delay case and v0.4 material
change have reviewed assessments. New cases remain explicitly `unreviewed` and do not
receive generated causal conclusions.

Two executable flows are locked:

1. `SOP-RCA-END-TO-END` — affected scope, qualification, active plan, lineage,
   counterfactual, policy rejection, and unresolved claims;
2. `RD-CHANGE-RISK-END-TO-END` — identity, AAS provenance, graph dependency boundary,
   and non-causal historical-condition match.

Every step returns evidence hashes, logical time, causal status, authority state, and
verification details. Offline replay is byte-locked in
`demo/v0.5.0/expected-results.json`; `groot-demo --live` additionally checks the live
PostgreSQL, TypeDB, Neo4j, and pgvector planes.
