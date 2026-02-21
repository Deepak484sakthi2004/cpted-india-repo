# Makefile — common developer commands
.PHONY: install dev migrate upgrade downgrade test lint format clean

# ─── Setup ───────────────────────────────────────────────────────────────────
install:
	python3.11 -m venv venv
	venv/bin/pip install --upgrade pip
	venv/bin/pip install -r requirements.txt
	cp -n .env.example .env || true
	@echo "✓ Done. Edit .env then run: make migrate"

# ─── Development server ───────────────────────────────────────────────────────
dev:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# ─── Database ────────────────────────────────────────────────────────────────
migrate:
	alembic upgrade head

downgrade:
	alembic downgrade -1

revision:
	@read -p "Migration message: " msg; \
	alembic revision --autogenerate -m "$$msg"

# ─── Testing ─────────────────────────────────────────────────────────────────
test:
	pytest tests/ -v

test-cov:
	pytest tests/ --cov=app --cov-report=term-missing --cov-report=html

# ─── Code quality ────────────────────────────────────────────────────────────
lint:
	ruff check app/ tests/

format:
	ruff format app/ tests/
	ruff check --fix app/ tests/

# ─── Production ──────────────────────────────────────────────────────────────
prod:
	gunicorn -c deploy/gunicorn.conf.py app.main:app

# ─── Cleanup ─────────────────────────────────────────────────────────────────
clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete
	rm -rf .pytest_cache htmlcov .coverage