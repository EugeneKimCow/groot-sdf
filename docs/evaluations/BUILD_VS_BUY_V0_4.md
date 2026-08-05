# v0.4 Build-vs-Buy Assessment

- **Status:** Conditional architecture assessment
- **As of:** 2026-08-05
- **Classification:** Not a vendor benchmark; no live-enterprise pilot

## Outcome

There is no defensible universal winner at v0.4. GROOT has measured synthetic
regression and local-model results, while Palantir has a broad set of documented
platform capabilities. No commercial quote, GROOT-scenario Palantir pilot,
enterprise security assessment, or production operating-cost measurement exists.
Consequently, the numeric scores in the machine-readable evaluation are transparent
planning estimates, not proof of price, performance, or business value.

## What the public documentation supports

Palantir documents an operational [Ontology](https://www.palantir.com/docs/foundry/ontology/overview)
with objects, links, actions, functions, security, and governance. Foundry
[Data Connection](https://www.palantir.com/docs/foundry/data-connection/overview)
documents managed synchronization and a broad connector framework. AIP provides
[Logic](https://www.palantir.com/docs/foundry/logic) and
[Evals](https://www.palantir.com/docs/foundry/aip-evals/overview), while Foundry
[Markings](https://www.palantir.com/docs/foundry/security/markings) provide inherited
access restrictions. The documented pro-code
[Agents](https://www.palantir.com/docs/foundry/agents/overview) capability is marked
beta as of this assessment. Foundry documents metered resource concepts in
[usage types](https://www.palantir.com/docs/foundry/resource-management/usage-types),
but an enterprise commercial quote is still required for this decision.

These sources establish product capabilities only. They do not establish delivery
effort, semantic fit, causal replay fidelity, operating cost, or performance on the
locked GROOT scenarios.

## Conditional choice

GROOT is preferable while the objective remains a bounded, evidence-governed semantic
fabric; custom identity and causal contracts are strategically important; the source
count remains manageable; and the organization accepts responsibility for semantic,
data, ML-agent, security, and operations engineering.

Palantir becomes preferable when enterprise-wide connectivity, integrated application
delivery, security administration, support, and time-to-production outweigh custom
semantic control—and only after a paid pilot reproduces the same competency questions,
policy rejections, evidence lineage, and replay guarantees.

A hybrid is credible if GROOT retains the authoritative semantic and evidence
contracts while Foundry supplies integration or operational workflow capabilities.
That option is acceptable only if the authority boundary is demonstrably singular;
duplicating governed meaning in both systems would invalidate the architecture.

## Evidence still required

Before a procurement or production decision:

1. obtain a scoped subscription, services, and support quote;
2. run the locked v0.3 S&OP and v0.4 R&D scenarios in a vendor pilot;
3. measure connector delivery, policy enforcement, evidence replay, latency, and
   operating effort using the same acceptance criteria;
4. complete security, privacy, data-residency, contractual, and exit-portability
   reviews;
5. replace planning scores with measured results and approved commercial inputs.

The complete assumptions and score calculation are in
`evaluations/v0.4.0-build-vs-buy.json`.
