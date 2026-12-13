UV ?= uv
BUN ?= bun
MAX_MESSAGES ?= 10
BACKFILL_WEEKS ?= 52
PORT ?= 8000

.DEFAULT_GOAL := help
.PHONY: help install sync backfill sync-unread sync-login summary web web-build web-dev weather calendar serve capture test clean

help: ## Show available targets
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "  %-14s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Install Python and Svelte/Vite dependencies
	$(UV) sync --group dev
	cd web && $(BUN) install

sync: ## Sync portal + weather data and update Markdown/ICS/data.json
	$(UV) run edookit-client sync --max-messages $(MAX_MESSAGES)

backfill: ## Backfill historical timetable weeks and uncached read messages
	$(UV) run edookit-client backfill --weeks $(BACKFILL_WEEKS)

sync-unread: ## Sync portal + weather including unread message bodies (marks them read)
	$(UV) run edookit-client sync --max-messages $(MAX_MESSAGES) --include-unread

sync-login: ## Force fresh login and sync portal + weather
	$(UV) run edookit-client sync --max-messages $(MAX_MESSAGES) --force-login

summary: ## Re-export outputs from data/snapshot.json and print summary.md
	$(UV) run edookit-client summary

web: ## Export normalized data.json for the Svelte frontend
	$(UV) run edookit-client web

web-build: ## Build Svelte frontend into data/output/web/ and export data.json
	rm -rf data/output/web/assets
	cd web && $(BUN) run build
	$(UV) run edookit-client web

web-dev: web ## Run Vite HMR dev server backed by data/output/web/data.json
	cd web && $(BUN) run dev

weather: ## Fetch Open-Meteo + Alojz.cz weather and update data.json
	$(UV) run edookit-client weather

calendar: ## Fetch configured family Google iCal feed and update data.json
	$(UV) run edookit-client calendar

serve: web ## Ensure Svelte build exists, refresh data.json, and serve on 127.0.0.1:$(PORT)
	@test -f data/output/web/index.html || $(MAKE) web-build
	$(UV) run python -m http.server $(PORT) --bind 127.0.0.1 --directory data/output/web

capture: ## Capture raw portal HTML pages into .local/captures/
	$(UV) run edookit-client capture

test: ## Run Python unit tests and Svelte typecheck
	$(UV) run pytest -v
	cd web && $(BUN) run check

clean: ## Remove generated outputs and test caches (keeps .env, session, and cached data)
	rm -rf data/output .pytest_cache .ruff_cache
