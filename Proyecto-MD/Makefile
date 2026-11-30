.DEFAULT_GOAL := help
DC := docker compose

.PHONY: help dev dev-d build stop status logs migrate migrations-check superuser test lint db-backup
help:
	@echo "dev · dev-d · build · stop · status · logs · migrate · migrations-check · superuser · test · lint · db-backup"

dev:
	$(DC) up --build

dev-d:
	$(DC) up -d --build --wait

build:
	$(DC) build

stop:
	$(DC) stop

status:
	$(DC) ps

logs:
	$(DC) logs -f

migrate:
	$(DC) exec web python manage.py migrate

migrations-check:
	$(DC) exec web python manage.py makemigrations --check --dry-run
	$(DC) exec web python manage.py migrate --check

superuser:
	$(DC) exec web python manage.py createsuperuser

test:
	$(DC) exec web pytest -q

lint:
	$(DC) exec frontend npm run lint

db-backup:
	$(DC) exec -T db sh -c 'pg_dump -Fc -U "$$POSTGRES_USER" "$$POSTGRES_DB"' > md-marketing.dump
