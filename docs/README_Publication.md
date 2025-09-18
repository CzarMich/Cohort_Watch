# Cohort_Watch – Publication-Ready README

Cohort_Watch is a lightweight, extensible framework for **rapid cohort monitoring and infection surveillance** built on open standards.
It combines parameterized openEHR AQL (mock/live), database-backed job management, automated reporting, and a minimal web console.

## Key Features
- **Multi-job execution** with DB-backed config/state (`jobs`, `job_runs`)
- **Postgres/SQLite** supported; Docker Compose ships with **Postgres 16**
- **Auth**: JWT login, optional API Key; **roles**: `admin` / `viewer`
- **Emailing**: SMTP with TLS/SSL, CSV + PDF attachments
- **Metrics**: per-job success rates and recent run summaries (API + UI)
- **Admin**: user CRUD, job create/update/delete, export latest CSV/PDF
- **UI**: Tailwind-based tabs (Jobs, Runs, Metrics, Users)

## Architecture (high-level)
- **API (FastAPI)**: authentication, job orchestration, metrics, exports
- **Engine**: AQL/Mock execution → CSV/PDF
- **DB**: Users, jobs, job runs, password reset tokens
- **Email**: SMTP for result delivery and password reset
- **UI**: Nginx-served static console (Tailwind)

See `docs/architecture.png` for a diagram.

## Quickstart (Docker Compose)
```bash
cd deploy
export JWT_SECRET=change-me
export API_KEY=optional-api-key
export EMAIL_HOST=smtp.example.com
export EMAIL_PORT=587
export EMAIL_USER=user@example.com
export EMAIL_PASSWORD=secret
export EMAIL_SENDER=cohortwatch@example.com
export EMAIL_RECIPIENTS=doctor@example.com
export SEED_ADMIN_EMAIL=admin@example.com
export SEED_VIEWER_EMAIL=viewer@example.com
export CORS_ALLOW_ORIGINS=http://localhost:8090
docker compose up --build
# UI:  http://localhost:8090/
# API: http://localhost:8000/docs
```

## API Overview
**Auth**
- `POST /auth/login` → `{username,password}` → JWT
- `POST /auth/change_password?old_password=...&new_password=...` (JWT)
- `POST /auth/request_reset?username=...` → email token
- `POST /auth/reset_password?token=...&new_password=...`

**Jobs (admin)**
- `POST /jobs` → create job `{name, description, recipients[]}`
- `PATCH /jobs/{id}` → update `{description, recipients[], is_active}`
- `DELETE /jobs/{id}` → delete job + runs
- `POST /jobs/{id}/run` → execute job, archive CSV/PDF, email recipients
- `GET /jobs` → list jobs

**Runs & Metrics**
- `GET /jobs/{id}/runs?limit=&offset=` → runs for a job
- `GET /job_runs?limit=&offset=` → all runs
- `GET /metrics/summary?n=` → last *n* runs per job + success rates
- `GET /metrics/job/{id}?n=` → detailed runs for a job

**Exports**
- `GET /jobs/{id}/export/csv` → latest archived CSV
- `GET /jobs/{id}/export/pdf` → latest archived PDF

## Security Notes
- Set a strong `JWT_SECRET`. Restrict `CORS_ALLOW_ORIGINS` in production.
- API Key provides read-only access; use header `X-API-Key`.
- Change seeded passwords immediately in production.

## Development (local without Docker)
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
export DB_URL=sqlite:///cohort_watch.db
uvicorn cohort_watch.api:app --reload
```
