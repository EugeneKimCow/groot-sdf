PYTHON ?= .venv/bin/python
TYPEDB_DB ?= groot

.PHONY: test test-typedb compose-check typedb-up schema-load infra-up aas-up down

test:
	$(PYTHON) -m unittest discover -s tests -v

test-typedb:
	GROOT_RUN_TYPEDB_INTEGRATION=1 $(PYTHON) -m unittest tests.test_typedb_integration -v

compose-check:
	docker compose config --quiet

typedb-up:
	docker compose up -d typedb

schema-load:
	$(PYTHON) tools/load_schema.py --db $(TYPEDB_DB) --recreate

infra-up:
	docker compose up -d postgres typedb neo4j

aas-up:
	docker compose --profile aas up -d aas-environment

down:
	docker compose --profile aas down
