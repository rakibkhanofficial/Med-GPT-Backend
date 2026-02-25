# Makefile for project automation

.PHONY: help install dev prod test clean migrate celery flower logs

help:
	@echo "Available commands:"
	@echo "  make install     - Install dependencies"
	@echo "  make dev         - Run development server"
	@echo "  make prod        - Run production server"
	@echo "  make test        - Run tests"
	@echo "  make clean       - Clean cache files"
	@echo "  make migrate     - Run database migrations"
	@echo "  make celery      - Start celery worker"
	@echo "  make flower      - Start flower monitoring"
	@echo "  make logs        - Tail logs"

install:
	pip install -r requirements.txt
	pip install -r requirements-dev.txt

dev:
	ENVIRONMENT=development uvicorn app.main:app --reload --host 0.0.0.0 --port 7000

prod:
	ENVIRONMENT=production ./gunicorn_entrypoint.sh

test:
	pytest tests/ -v --cov=app --cov-report=html

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name "*.pyd" -delete
	find . -type f -name ".coverage" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	find . -type d -name "*.egg" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name "htmlcov" -exec rm -rf {} +

migrate:
	alembic upgrade head

migration:
	alembic revision --autogenerate -m "$(message)"

celery:
	ENVIRONMENT=development celery -A app.workers.celery_app worker --loglevel=info --concurrency=2

celery-prod:
	ENVIRONMENT=production ./celery_entrypoint.sh

flower:
	ENVIRONMENT=development celery -A app.workers.celery_app flower --port=5555

logs:
	tail -f logs/*.log

docker-build:
	docker-compose build

docker-up:
	docker-compose up -d

docker-down:
	docker-compose down

docker-logs:
	docker-compose logs -f

backup-db:
	./scripts/backup_db.py

restore-db:
	./scripts/restore_db.py $(file)