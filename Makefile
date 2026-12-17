STATE ?= MS
PY ?= python3

.PHONY: install check lint type test fmt build links validate summary review

install:            ## dev install
	$(PY) -m pip install -e ".[dev]"

check: lint type test   ## everything CI runs

lint:
	ruff check . && ruff format --check .
type:
	mypy
test:
	pytest --cov=civic_scorecard --cov-report=term-missing
fmt:
	ruff check --fix . && ruff format .

build:              ## rebuild list for $(STATE) from Census + Wikidata + overrides
	civic-scorecard build --state $(STATE)
links:              ## link-check every website for $(STATE)
	civic-scorecard check --state $(STATE)
validate:
	civic-scorecard validate --state $(STATE)
summary:
	civic-scorecard summary --state $(STATE)
review:             ## rows a human needs to look at, as CSV
	civic-scorecard review --state $(STATE)
