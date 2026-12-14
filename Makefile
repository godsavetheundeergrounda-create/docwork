.PHONY: sync env up test stack-check fe-check

sync:
	cd backend && uv sync

env:
	@test -f backend/.env || cp .env.example backend/.env
	@echo "backend/.env ready (edit LLM_API_KEY if needed)"

up:
	docker compose up -d postgres

stack-check:
	docker compose ps
	curl -fsS http://127.0.0.1:8765/api/health

test:
	cd backend && uv run python ../tests/ops/smoke_test.py

fe-check:
	cd frontend && npm ci && npm run build
