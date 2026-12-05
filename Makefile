.PHONY: up full down logs seed test

# Backend saja, langsung jalan.
up:
	bash run.sh

# Backend + SearXNG + Obscura.
full:
	bash run.sh full

down:
	bash run.sh down

logs:
	bash run.sh logs

# Tambah kandidat sintetis ke database di dalam container backend.
seed:
	docker compose exec backend python -m scripts.seed_synthetic

# Test lokal (butuh .venv). Live dikecualikan secara default.
test:
	.venv/bin/python -m pytest -q
