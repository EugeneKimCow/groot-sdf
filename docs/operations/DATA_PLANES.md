# v0.4 data-plane operations

| Plane | Ownership | Rebuild command |
|---|---|---|
| AAS repository | Received AAS documents | `make test-basyx` |
| PostgreSQL | Operational quantities and synthetic demo snapshots | `make operational-load && make demo-load` |
| TypeDB | Canonical identity, scope, lineage, reviewed meaning, provenance | `make typedb-release-load` |
| Neo4j | Derived dependency projection | `make projection-build` |
| pgvector | Derived document retrieval projection | `make vector-load` |
| Evidence ledger | Replayable assessment and authority state | `make ledger-build` |

`typedb-release-load` recreates only `TYPEDB_REPLAY_DB` (default
`groot_v0_4_replay`) and then loads the AAS grounding, v0.3 RCA, and v0.4 R&D
projection in order. Because it deletes that named replay database, use a different
explicit name for any database that must be retained.

`operational-load` replaces only the locked synthetic S&OP scenario in PostgreSQL.
Neither loader treats generated model output as authority. The committed release
manifests verify input hashes before the semantic replay begins.

For v0.5, `make demo-prepare` performs the complete ordered replay into PostgreSQL,
TypeDB database `groot_v0_5_demo`, Neo4j, and pgvector.
