# Governed Query CLI and API

## Prepare the synthetic demo

```bash
make infra-up
make neo4j-up
make demo-prepare
make test-query
```

`demo-prepare` loads the locked operational scenario and v0.5 sample data into
PostgreSQL, rebuilds pgvector and Neo4j projections, and recreates only the explicitly
named TypeDB demo database (`groot_v0_5_demo` by default).

## CLI

```bash
groot-query --list
groot-query --live --cq CQ-11
groot-query --live --cq CQ-05 --param planId=DEMO-PLAN-DEMAND-v1
groot-query --live --question "R&D 소재 변경이 과거 실패 조건을 다시 도입합니까?"
groot-query --live --llm-route --question "공급 위험 경로는 인과 주장입니까?"
groot-demo --live
```

The local model can select only a catalogued CQ ID. It cannot supply SQL, TypeQL,
Cypher, query parameters, or an action.

## Local JSON API

```bash
groot-query-api --live
curl http://127.0.0.1:8787/health
curl -X POST http://127.0.0.1:8787/v1/query \
  -H 'Content-Type: application/json' \
  -d '{"cqId":"CQ-07"}'
```

Endpoints:

- `GET /health`
- `GET /v1/catalog`
- `POST /v1/query` with exactly one of `cqId` or `question`, plus optional
  allowlisted `parameters`

The server binds to `127.0.0.1` by default. A non-loopback bind requires explicit
`GROOT_QUERY_ALLOW_REMOTE=1`. This opt-in is only a network binding control; real
deployment still requires authentication, TLS, authorization, rate limiting, and an
approved security design.
