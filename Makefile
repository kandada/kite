.PHONY: dev test lint clean migrate

dev:
	uvicorn api.app:create_app --factory --host 0.0.0.0 --port 8520 --reload

test:
	pytest tests/ -v --cov=api --cov=config --cov=core --cov=infra --cov=cli --cov-report=term-missing

lint:
	ruff check api/ config/ core/ infra/ cli/ agent/ worker/ migrations/ tests/

format:
	ruff format api/ config/ core/ infra/ cli/ agent/ worker/ migrations/ tests/

typecheck:
	mypy api/ config/ core/ infra/ cli/ agent/ worker/

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete

migrate:
	alembic upgrade head

migration:
	alembic revision --autogenerate -m "$(msg)"

docker-build:
	docker compose build

docker-up:
	docker compose up -d

docker-down:
	docker compose down
