# Ontology Requirements

## Purpose

Provide a technology-independent conceptual contract that lets GROOT connect S&OP
plans, decisions, operational facts, supplier AAS assets, documents, norms, and
evidence without collapsing their distinct meanings.

## Initial scope

- canonical identity across PLM, ERP/SCM, QMS, LIMS, documents, and AAS;
- material–product composition and qualification context;
- plan versions, scopes, assumptions, and supersession;
- observations, deviations, hypotheses, causal assessments, and counterfactual tests;
- norms, exceptions, authority, signatures, decisions, and evidence;
- AAS grounding without reproducing the entire AAS metamodel in TypeDB.

## Essential distinctions

- type asset vs instance asset;
- plan vs execution vs observation;
- requirement vs permission vs recommendation;
- candidate assertion vs approved fact;
- mention vs finding;
- graph dependency vs causal claim;
- technical compatibility vs organizational approval;
- unknown vs false;
- valid time vs recording time;
- external AAS assertion vs internal enterprise authority.

## Quality requirements

- Every modeled concept has a natural-language definition and identity criterion.
- Every n-ary relation documents why binary decomposition would be unsafe.
- Every consequential query links its answer to source and norm evidence.
- Every semantic change runs competency and negative tests.
- Every unresolved identity or semantic ID remains explicit and reviewable.
- TypeDB schema modules must load and commit against the pinned TypeDB version.

## Standards alignment

The application ontology will document selective alignments with:

- Asset Administration Shell specifications and selected IDTA submodels;
- Industrial Ontologies Foundry patterns where they clarify manufacturing identity;
- OMG SBVR for business vocabulary and rules;
- W3C PROV for entities, activities, agents, and derivation.

Alignment does not imply importing an external upper ontology wholesale.
