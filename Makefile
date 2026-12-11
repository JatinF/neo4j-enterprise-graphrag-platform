.PHONY: up install test lint seed bench profile api

up:        ; docker compose up -d neo4j
install:   ; pip install -e ".[dev]"
lint:      ; ruff check src tests scripts
test:      ; pytest -q
seed:      ; graphrag migrate && graphrag seed && graphrag enrich
bench:     ; graphrag benchmark --out results/latest
profile:   ; graphrag profile --out results/latest/profile.md
api:       ; uvicorn graphrag_platform.api.main:app --reload
