# GROOT contributor rules

The repository-level `../AGENTS.md` remains authoritative. These rules add GROOT-specific constraints.

- Treat `sources/raw/**`, `aas/packages/**`, and `tests/gold/**` as immutable fixtures once introduced.
- Never change a golden root cause or competency answer merely to pass a test.
- The AAS repository owns received AAS documents; TypeDB stores grounded enterprise meaning and provenance.
- Neo4j and vector indexes are derived projections and must be reproducible from authoritative inputs.
- A graph path is not a causal proof. Causal claims require explicit evidence and, when applicable,
  a counterfactual test.
- Agent-generated TypeQL or SQL is read-only until it passes parse, schema, scope, and fixture gates.
- Consequential actions require policy and authority validation outside the language model.
- Every implementation change requires regression tests.
