PYTHON ?= .venv/bin/python
TYPEDB_DB ?= groot
TYPEDB_REPLAY_DB ?= groot_v0_4_replay
TYPEDB_DEMO_DB ?= groot_v0_5_demo
LLM_SOURCE_MODEL ?= hf.co/unsloth/Qwen3.5-35B-A3B-GGUF:Q5_K_M
LLM_MODEL ?= groot/qwen3.5-35b-a3b:q5-k-m-64k

.PHONY: test test-scenario test-typedb test-postgres test-pgvector test-query test-basyx test-neo4j test-llm test-release compose-check postgres-up typedb-up neo4j-up schema-load typedb-release-load typedb-demo-load infra-up aas-up operational-load demo-load demo-prepare demo-run projection-build neo4j-load vector-build vector-load query-list query-cq11 query-llm query-intent-eval query-api ledger-build llm-enable llm-pull llm-start llm-status llm-bench llm-eval down

test:
	$(PYTHON) -m unittest discover -s tests -v

test-scenario:
	$(PYTHON) -m unittest tests.test_sop_scenario -v

test-typedb:
	GROOT_RUN_TYPEDB_INTEGRATION=1 $(PYTHON) -m unittest tests.test_typedb_integration -v

test-postgres:
	GROOT_RUN_POSTGRES_INTEGRATION=1 $(PYTHON) -m unittest tests.test_postgres_integration -v

test-pgvector:
	GROOT_RUN_PGVECTOR_INTEGRATION=1 $(PYTHON) -m unittest tests.test_pgvector_integration -v

test-query:
	GROOT_RUN_QUERY_INTEGRATION=1 TYPEDB_DEMO_DB="$(TYPEDB_DEMO_DB)" $(PYTHON) -m unittest tests.test_governed_query_integration -v

test-basyx:
	GROOT_RUN_BASYX_INTEGRATION=1 $(PYTHON) -m unittest tests.test_basyx_integration -v

test-neo4j:
	GROOT_RUN_NEO4J_INTEGRATION=1 $(PYTHON) -m unittest tests.test_neo4j_integration -v

test-llm:
	GROOT_RUN_LLM_INTEGRATION=1 GROOT_LLM_MODEL="$(LLM_MODEL)" $(PYTHON) -m unittest tests.test_llm_integration -v

test-release:
	$(PYTHON) -m unittest tests.test_release tests.test_rca tests.test_rd tests.test_retrieval tests.test_reuse tests.test_build_vs_buy tests.test_demo tests.test_demo_flow tests.test_query_catalog tests.test_query_service tests.test_query_intent -v

compose-check:
	docker compose config --quiet

postgres-up:
	docker compose up -d --wait postgres

typedb-up:
	docker compose up -d typedb

neo4j-up:
	docker compose up -d neo4j

schema-load:
	$(PYTHON) tools/load_schema.py --db $(TYPEDB_DB) --recreate

typedb-release-load:
	$(PYTHON) tools/load_release_typedb.py --db $(TYPEDB_REPLAY_DB) --recreate

typedb-demo-load:
	$(PYTHON) tools/load_demo_typedb.py --db $(TYPEDB_DEMO_DB) --recreate

infra-up:
	docker compose up -d postgres typedb neo4j

aas-up:
	docker compose --profile aas up -d aas-environment

operational-load:
	$(PYTHON) tools/load_sop_postgres.py

demo-load:
	$(PYTHON) tools/load_demo_data.py

demo-prepare: operational-load demo-load vector-load typedb-demo-load neo4j-load

demo-run:
	$(PYTHON) -m groot.demo_cli --live

projection-build:
	$(PYTHON) tools/build_v0_2_projection.py

neo4j-load:
	$(PYTHON) tools/load_neo4j_projection.py

vector-build:
	$(PYTHON) tools/build_v0_4_vector_index.py

vector-load:
	$(PYTHON) tools/load_pgvector.py

query-list:
	$(PYTHON) -m groot.query_cli --list

query-cq11:
	$(PYTHON) -m groot.query_cli --live --cq CQ-11

query-api:
	$(PYTHON) -m groot.query_api_cli --live

ledger-build:
	$(PYTHON) tools/build_v0_3_ledger.py llm/evaluations/2026-08-05-v0.3.0-release.json

llm-enable:
	docker desktop enable model-runner

llm-pull: llm-enable
	docker model pull "$(LLM_SOURCE_MODEL)"
	@docker model inspect "$(LLM_MODEL)" >/dev/null 2>&1 || docker model package --from "$(LLM_SOURCE_MODEL)" --context-size 65536 "$(LLM_MODEL)"

llm-start:
	docker model run --detach "$(LLM_MODEL)"

llm-status:
	docker model status
	docker model list

llm-bench:
	GROOT_LLM_MODEL="$(LLM_MODEL)" $(PYTHON) tools/benchmark_llm.py

llm-eval:
	GROOT_LLM_MODEL="$(LLM_MODEL)" $(PYTHON) tools/evaluate_llm.py --typedb

query-llm:
	GROOT_LLM_MODEL="$(LLM_MODEL)" $(PYTHON) -m groot.query_cli --live --llm-route --question "R&D 소재 변경이 과거 실패 조건을 다시 도입합니까?"

query-intent-eval:
	GROOT_LLM_MODEL="$(LLM_MODEL)" $(PYTHON) tools/evaluate_query_intent.py

down:
	docker compose --profile aas down
