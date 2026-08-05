PYTHON ?= .venv/bin/python
TYPEDB_DB ?= groot
TYPEDB_REPLAY_DB ?= groot_v0_4_replay
LLM_SOURCE_MODEL ?= hf.co/unsloth/Qwen3.5-35B-A3B-GGUF:Q5_K_M
LLM_MODEL ?= groot/qwen3.5-35b-a3b:q5-k-m-64k

.PHONY: test test-scenario test-typedb test-postgres test-basyx test-neo4j test-llm test-release compose-check postgres-up typedb-up neo4j-up schema-load typedb-release-load infra-up aas-up operational-load projection-build vector-build ledger-build llm-enable llm-pull llm-start llm-status llm-bench llm-eval down

test:
	$(PYTHON) -m unittest discover -s tests -v

test-scenario:
	$(PYTHON) -m unittest tests.test_sop_scenario -v

test-typedb:
	GROOT_RUN_TYPEDB_INTEGRATION=1 $(PYTHON) -m unittest tests.test_typedb_integration -v

test-postgres:
	GROOT_RUN_POSTGRES_INTEGRATION=1 $(PYTHON) -m unittest tests.test_postgres_integration -v

test-basyx:
	GROOT_RUN_BASYX_INTEGRATION=1 $(PYTHON) -m unittest tests.test_basyx_integration -v

test-neo4j:
	GROOT_RUN_NEO4J_INTEGRATION=1 $(PYTHON) -m unittest tests.test_neo4j_integration -v

test-llm:
	GROOT_RUN_LLM_INTEGRATION=1 GROOT_LLM_MODEL="$(LLM_MODEL)" $(PYTHON) -m unittest tests.test_llm_integration -v

test-release:
	$(PYTHON) -m unittest tests.test_release tests.test_rca tests.test_rd tests.test_retrieval tests.test_reuse tests.test_build_vs_buy -v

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

infra-up:
	docker compose up -d postgres typedb neo4j

aas-up:
	docker compose --profile aas up -d aas-environment

operational-load:
	$(PYTHON) tools/load_sop_postgres.py

projection-build:
	$(PYTHON) tools/build_v0_2_projection.py

vector-build:
	$(PYTHON) tools/build_v0_4_vector_index.py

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

down:
	docker compose --profile aas down
