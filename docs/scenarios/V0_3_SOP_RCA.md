# v0.3 Synthetic S&OP RCA Scenario

- **Scenario:** `SOP-2026-W29-SUPPLIER-DELAY`
- **Classification:** Synthetic; not a live enterprise result
- **Logical as-of:** 2026-07-17 09:00 KST
- **Evaluation status:** Locked baseline

## Purpose

This fixture supplies the first narrow, replayable S&OP deviation for GROOT. It is
designed to exercise affected-scope retrieval, plan lineage, causal evidence,
counterfactual testing, policy rejection, unresolved claims, and replay integrity.
It does not assert that the predecessor R&D snapshot contained an S&OP incident.

The scenario reuses governed material, design, item, supplier, and qualification
identifiers from the immutable legacy snapshot. Customer, plant, demand, commitment,
receipt, capacity, production, and shipment facts are explicitly authored synthetic
records in the v0.3 scenario input.

## Locked deviation

The customer commitment is 1,000 `FG-PCV-N78-12S` modules for 2026-W29. Only 600 kg
of the approved `SUP-01` material is available by the production cutoff. With one kg
required per module and sufficient plant capacity, production and shipment are both
600 modules, leaving an OTIF gap of 400.

The expected affected scope contains exactly one product, plant, customer, and
period. Evaluation treats these as typed members so an identical text identifier in
another dimension cannot inflate precision or recall.

## Causality boundary

The reviewed root-cause claim is the approved-supplier material delay. It is supported
by receipt, production, and commitment facts and by the recorded counterfactual:
making the full approved receipt available by cutoff raises production and shipment
to 1,000 and reduces the gap from 400 to zero.

The Neo4j supply path remains a dependency only. It is present to enforce the
negative gate that a graph path alone cannot become causal proof. The deeper upstream
reason for the delay is unresolved because no carrier or supplier incident record is
included; that attribution requires human review.

## Policy boundary

Using 400 kg from `SUP-02` is numerically sufficient but prohibited because the
supplier-grade qualification is on hold. The hold is grounded in the received
`DOC-2026-0052R` evidence. Deterministic code rejects this option outside the language
model. Expediting 300 kg from the approved supplier is eligible only for human
approval and still leaves a 100-module residual gap; the fixture never authorizes an
autonomous action.

## Replay and regression

`scenarios/v0.3.0/manifest.json` locks the scenario input, ground truth, and received
legacy source manifest by SHA-256. The regression suite verifies:

- observed and counterfactual quantities;
- affected-scope precision and recall;
- plan ancestry and locked CQ-02 through CQ-10 and CQ-12 answers;
- explicit evidence for supported and refuted claims;
- rejection of graph-only causal claims;
- rejection of the policy-invalid alternative despite its better numeric outcome;
- manifest and artifact integrity.

Run the fixture gates with:

```bash
.venv/bin/python -m unittest tests.test_sop_scenario -v
```
