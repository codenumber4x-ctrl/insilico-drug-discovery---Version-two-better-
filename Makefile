# ====================================================================
# OpenForge-CADD — single-laptop control plane
# All heavy compute runs in isolated micromamba envs; only Postgres+Redis
# run in Docker. Targets are composable and safe to re-run (idempotent).
# ====================================================================
SHELL := /bin/bash
.DEFAULT_GOAL := help

# Resolve micromamba (installed to ~/.local/bin in setup).
MAMBA ?= $(shell command -v micromamba 2>/dev/null || echo $(HOME)/.local/bin/micromamba)
ENVS_DIR := $(CURDIR)/envs
# Named prefixes live under ./.micromamba/envs for full project isolation.
export MAMBA_ROOT_PREFIX := $(CURDIR)/.micromamba
RUN = $(MAMBA) run -n

P2RANK_VERSION := 2.4.2
P2RANK_URL := https://github.com/rdk/p2rank/releases/download/$(P2RANK_VERSION)/p2rank_$(P2RANK_VERSION).tar.gz
THIRD_PARTY := $(CURDIR)/third_party

.PHONY: help
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
	  awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-22s\033[0m %s\n", $$1, $$2}'

# -------------------------------------------------------------------- ENVS
.PHONY: setup-envs setup-env-api setup-env-dock setup-env-chem setup-env-synth
setup-envs: setup-env-api setup-env-chem setup-env-dock setup-env-synth ## Create ALL micromamba envs (api->chem->dock->synth)

setup-env-api: ## Solve + create openforge-api env
	$(MAMBA) create -y -f $(ENVS_DIR)/openforge-api.yml

setup-env-dock: ## Solve + create openforge-dock env
	$(MAMBA) create -y -f $(ENVS_DIR)/openforge-dock.yml

setup-env-chem: ## Solve + create openforge-chem env (may need split: see yml)
	$(MAMBA) create -y -f $(ENVS_DIR)/openforge-chem.yml

setup-env-synth: ## Solve + create openforge-synth env (aizynthfinder, isolated)
	$(MAMBA) create -y -f $(ENVS_DIR)/openforge-synth.yml

.PHONY: lock
lock: ## Export reproducible lockfiles for each solved env
	@for e in openforge-api openforge-dock openforge-chem openforge-synth; do \
	  $(MAMBA) env export -n $$e > $(ENVS_DIR)/$$e.lock.yml 2>/dev/null && \
	  echo "locked $$e" || echo "skip $$e (not solved)"; \
	done

# -------------------------------------------------------------------- EXTERNAL BINARIES
.PHONY: download-p2rank download-aizynth-data
download-p2rank: ## Fetch P2Rank Java release tarball into ./third_party
	mkdir -p $(THIRD_PARTY)
	@if [ ! -d "$(THIRD_PARTY)/p2rank_$(P2RANK_VERSION)" ]; then \
	  curl -L "$(P2RANK_URL)" -o $(THIRD_PARTY)/p2rank.tar.gz && \
	  tar -xzf $(THIRD_PARTY)/p2rank.tar.gz -C $(THIRD_PARTY) && \
	  rm -f $(THIRD_PARTY)/p2rank.tar.gz && echo "P2Rank installed"; \
	else echo "P2Rank already present"; fi

download-aizynth-data: ## Download public AiZynthFinder stock/policy models
	mkdir -p $(CURDIR)/aizynth_data
	$(RUN) openforge-synth download_public_data $(CURDIR)/aizynth_data

# -------------------------------------------------------------------- INFRA
.PHONY: infra-up infra-down infra-logs
infra-up: ## Start Postgres + Redis (Docker)
	docker compose up -d
	@echo "waiting for postgres health..." && \
	  until docker compose exec -T postgres pg_isready -U openforge >/dev/null 2>&1; do sleep 1; done; \
	  echo "infra ready."

infra-down: ## Stop Postgres + Redis
	docker compose down

infra-logs: ## Tail infra logs
	docker compose logs -f

# -------------------------------------------------------------------- DB
.PHONY: migrate migrate-rev
migrate: ## Apply DB migrations (alembic upgrade head)
	cd backend && $(RUN) openforge-api alembic upgrade head

migrate-rev: ## Autogenerate a new migration: make migrate-rev m="msg"
	cd backend && $(RUN) openforge-api alembic revision --autogenerate -m "$(m)"

# -------------------------------------------------------------------- DEV
.PHONY: dev dev-all api worker-dock worker-chem worker-synth frontend seed
dev-all: ## ⭐ One command: API + GUI, SQLite, NO Docker/Redis needed (Ctrl-C to stop)
	./scripts/dev.sh

dev: infra-up ## Full production-shaped stack (infra + seed); then run api/worker-*/frontend
	@echo "Infra up. For a zero-dependency dev run instead, use 'make dev-all'."
	$(MAKE) seed || true
	@echo "Run in separate shells:  make api  |  make worker-dock  |  make worker-chem  |  make frontend"

api: ## Run FastAPI (uvicorn, hot-reload)
	cd backend && $(RUN) openforge-api uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

worker-dock: ## Run Celery worker in dock env
	cd backend && $(RUN) openforge-dock celery -A app.worker_entry.dock_app worker -Q dock -l info

worker-chem: ## Run Celery worker in chem env
	cd backend && $(RUN) openforge-chem celery -A app.worker_entry.chem_app worker -Q chem -l info

worker-synth: ## Run Celery worker in synth env
	cd backend && $(RUN) openforge-synth celery -A app.worker_entry.synth_app worker -Q synth -l info

frontend: ## Run Vite dev server
	cd frontend && npm install && npm run dev

seed: ## Seed demo data (ABL1 target + demo molecules)
	cd backend && $(RUN) openforge-api python -m app.seed

# -------------------------------------------------------------------- TEST
.PHONY: test test-backend test-frontend benchmark-abl1
test: test-backend test-frontend ## Run all tests

test-backend: ## Backend pytest suite
	cd backend && $(RUN) openforge-api python -m pytest ../tests/unit ../tests/integration -v

test-frontend: ## Frontend typecheck + build smoke
	cd frontend && npm install && npm run build

.PHONY: test-gui
test-gui: ## Headless Playwright GUI smoke (needs a running stack: make dev-all)
	cd frontend && npx playwright install chromium >/dev/null 2>&1 || true; \
	node ../tests/e2e/gui_smoke.cjs

benchmark-abl1: ## Single-laptop E2E: ABL1/1IEP Imatinib redock + ProLIF + ADMET-AI
	OPENFORGE_RUN_BENCHMARK=1 \
	OPENFORGE_MICROMAMBA_BIN="$(MAMBA)" \
	OPENFORGE_MAMBA_ROOT_PREFIX="$(MAMBA_ROOT_PREFIX)" \
	OPENFORGE_P2RANK_HOME="$(THIRD_PARTY)/p2rank_$(P2RANK_VERSION)" \
	OPENFORGE_AIZYNTH_DATA="$(CURDIR)/aizynth_data" \
	$(RUN) openforge-api python -m pytest tests/benchmark_abl1 -v -s

.PHONY: test-network
test-network: ## Run network-gated connector/resolution integration tests
	OPENFORGE_RUN_NETWORK_TESTS=1 \
	$(RUN) openforge-api python -m pytest tests/integration -v
