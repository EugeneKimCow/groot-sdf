# Trust and Authority Model

## Trust order

GROOT does not use one universal source-precedence list. Authority is scoped by claim.

| Claim | Authority |
|---|---|
| Purchase, inventory, demand, and execution facts | owning RDBMS / warehouse snapshot |
| Supplier-provided asset data | received AAS package or endpoint snapshot |
| Enterprise canonical identity | approved TypeDB mapping assertion |
| Qualification and policy applicability | signed norm and approval graph |
| Document interpretation | reviewed finding; raw mention is insufficient |
| Decision conclusion | evidence-backed decision record and required authority |

## Assertion lifecycle

```text
observed or extracted
→ candidate
→ syntactically valid
→ identity grounded
→ conflict checked
→ reviewed
→ approved/signed
→ active
```

## Agent boundary

Agents may:

- retrieve scoped facts and evidence;
- generate hypotheses and alternatives;
- request deterministic validation;
- run approved counterfactual models;
- propose actions and approvals.

Agents may not:

- activate norms;
- grant their own authority;
- convert confidence into fact status;
- bypass query safety gates;
- write directly to operational systems through analysis tools.

## Causal-claim boundary

A graph path or temporal sequence is evidence of possible dependence, not sufficient
proof of causality. A causal assessment records supporting evidence, refuting evidence,
counterfactual tests, scope, confidence, and reviewer status separately.
