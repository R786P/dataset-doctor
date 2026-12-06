.PHONY: install dev test lint format coverage run docker clean

install:
	pip install -r requirements.lock

dev:
	pip install -r requirements-dev.txt

test:
	pytest -q

coverage:
	pytest --cov=app --cov-report=term-missing --cov-report=html

lint:
	ruff check .

format:
	ruff format .

run:
	uvicorn app.main:app --reload

docker:
	docker build -t dataset-doctor .

clean:
	rm -rf .pytest_cache .ruff_cache .coverage coverage.xml htmlcov dist build *.egg-info
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
