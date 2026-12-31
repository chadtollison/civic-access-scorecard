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
	pytest --cov=fairsite_scorecard --cov-report=term-missing
fmt:
	ruff check --fix . && ruff format .

build:              ## rebuild list for $(STATE) from Census + Wikidata + overrides
	fairsite-scorecard build --state $(STATE)
links:              ## link-check every website for $(STATE)
	fairsite-scorecard check --state $(STATE)
validate:
	fairsite-scorecard validate --state $(STATE)
summary:
	fairsite-scorecard summary --state $(STATE)
review:             ## rows a human needs to look at, as CSV
	fairsite-scorecard review --state $(STATE)
