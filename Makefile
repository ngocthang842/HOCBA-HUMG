.PHONY: up down logs migrate seed test train-intent dev-backend dev-frontend

up:
	docker compose -f infra/docker-compose.yml --env-file .env up -d --build

down:
	docker compose -f infra/docker-compose.yml down

logs:
	docker compose -f infra/docker-compose.yml logs -f

migrate:
	cd backend && alembic upgrade head

seed:
	cd backend && python scripts/seed.py

train-intent:
	cd backend && python scripts/augment_faq.py && python scripts/train_intent.py

test:
	cd backend && pytest -v
	cd frontend && npm test

dev-backend:
	cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-frontend:
	cd frontend && npm run dev
