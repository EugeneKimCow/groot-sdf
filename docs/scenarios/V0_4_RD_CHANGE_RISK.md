# v0.4 R&D material-change risk scenario

`RND-2026-014-H2-REINTRODUCTION` asks CQ-11: whether proposed plan
`PLN-2026-014` reintroduces a historical failure condition.

The proposed DN-C-2402 B design uses binder item `ITM-100702`, canonical material
`MDS-MAT-0007`, supplier grade `FC-PV905H`, NMP processing, and a high-temperature
storage test. Historical build `BLD-2605` used the same binder/solvent/test conditions
and experiment `EXP-2026-0074` failed. Warehouse replay yields 92.1% mean capacity
retention and 9.6% mean thickness change; the report records residual NMP at 820 ppm
against a 300 ppm management limit.

This is a historical condition match, not a cross-design causal conclusion. The
target and historical designs differ in design, form factor, cathode generation, and
unknown target drying profile. The locked answer therefore requires targeted
verification before approval and prohibits autonomous execution.

The replay manifest binds the scenario, golden answer, and received legacy manifest:
`scenarios/v0.4.0/manifest.json`. `make test-release` verifies the replay, vector
projection, TypeDB query contract, reuse metrics, and authority boundary.
