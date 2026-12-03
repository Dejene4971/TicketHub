# TicketHub — Ticket Sales and Event Booking System

> Status: **Phase 0 (Project Setup & Docker Skeleton)** — full documentation will be completed in Phase 8.

## Quick Start (Docker Compose)

1. Copy the environment template:
   ```bash
   cp .env.example .env
   ```
2. Build and start PostgreSQL + Django backend:
   ```bash
   docker compose up --build
   ```
3. Verify the API:
   - Health check: `http://localhost:8000/api/health/`
   - Swagger UI: `http://localhost:8000/api/docs/`
   - OpenAPI Schema: `http://localhost:8000/api/schema/`

## Database Migrations

Migrations run automatically on container startup via `backend/entrypoint.sh`.

To run migrations manually:
```bash
docker compose exec backend python manage.py migrate
```

To generate new migrations after model changes:
```bash
docker compose exec backend python manage.py makemigrations
```

## Running Tests

```bash
docker compose run --rm backend pytest -q
```
