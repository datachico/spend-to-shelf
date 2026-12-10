# Spend to Shelf: one command per pipeline step, `make all` for everything.

VENV    ?= .venv

# Opt out of Evidence usage stats during builds.
export SEND_ANONYMOUS_USAGE_STATS := no

PY      := $(VENV)/bin/python
DBT     := $(abspath $(VENV))/bin/dbt
DB      := warehouse/spend_to_shelf.duckdb
DBT_RUN := cd transform && $(DBT)
DBT_ARGS := --profiles-dir .

.PHONY: help setup generate samples load build test docs export dashboard dev site all clean

help: ## List the commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  make %-10s %s\n", $$1, $$2}'

setup: ## Install Python and Node dependencies
	python3 -m venv $(VENV)
	$(PY) -m pip install --quiet --upgrade pip
	$(PY) -m pip install --quiet -r requirements.txt
	cd dashboard && npm ci

generate: ## Write the synthetic source files into raw/ (answer key in truth/)
	$(PY) -m generator --out raw --truth truth

samples: ## Regenerate and refresh the small committed examples in samples/
	$(PY) -m generator --out raw --truth truth --samples samples

load: ## Load raw/ into the DuckDB warehouse
	$(PY) -m loader --raw raw --db $(DB)

build: ## Run dbt seeds, models and tests
	$(DBT_RUN) build $(DBT_ARGS)

test: ## Run dbt tests only
	$(DBT_RUN) test $(DBT_ARGS)

docs: ## Generate dbt docs as one static HTML file
	$(DBT_RUN) docs generate --static $(DBT_ARGS)

export: ## Export the marts to Parquet for the dashboard
	$(PY) scripts/export_marts.py --db $(DB) --out warehouse/exports

dashboard: export ## Build the Evidence dashboard as a static site
	cd dashboard && npm run sources:strict && npm run build:strict

dev: export ## Run the dashboard locally with live reload
	cd dashboard && npm run sources && npm run dev

site: dashboard docs ## Assemble the site published to GitHub Pages
	rm -rf _site
	mkdir -p _site/dbt-docs _site/exports
	cp -R dashboard/build/. _site/
	cp transform/target/static_index.html _site/dbt-docs/index.html
	cp warehouse/exports/*.parquet _site/exports/
	touch _site/.nojekyll

all: generate load build site ## Run the whole pipeline end to end

clean: ## Remove generated data and build output
	rm -rf raw truth warehouse _site transform/target transform/logs dashboard/build dashboard/.evidence/template
