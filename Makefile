PYTHON ?= .venv/bin/python
TYPEDB_DB ?= groot

.PHONY: test test-typedb test-basyx test-neo4j compose-check typedb-up neo4j-up schema-load infra-up aas-up projection-build down

test:
	$(PYTHON) -m unittest discover -s tests -v

test-typedb:
	GROOT_RUN_TYPEDB_INTEGRATION=1 $(PYTHON) -m unittest tests.test_typedb_integration -v

test-basyx:
	GROOT_RUN_BASYX_INTEGRATION=1 $(PYTHON) -m unittest tests.test_basyx_integration -v

test-neo4j:
	GROOT_RUN_NEO4J_INTEGRATION=1 $(PYTHON) -m unittest tests.test_neo4j_integration -v

compose-check:
	docker compose config --quiet

typedb-up:
	docker compose up -d typedb

neo4j-up:
	docker compose up -d neo4j

schema-load:
	$(PYTHON) tools/load_schema.py --db $(TYPEDB_DB) --recreate

infra-up:
	docker compose up -d postgres typedb neo4j

aas-up:
	docker compose --profile aas up -d aas-environment

projection-build:
	$(PYTHON) tools/build_v0_2_projection.py

down:
	docker compose --profile aas down
