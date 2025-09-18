

---

## Quickstart with Postgres

```bash
cd deploy
export JWT_SECRET=change-me
export EMAIL_HOST=smtp.example.com
export EMAIL_PORT=587
export EMAIL_USER=user@example.com
export EMAIL_PASSWORD=secret
export EMAIL_SENDER=cohortwatch@example.com
export EMAIL_RECIPIENTS=doctor@example.com,researcher@example.org
docker compose up --build
```

**API Endpoints** (FastAPI):
- `GET /health`
- `POST /auth/login` (body: `{username,password}`)
- `GET /jobs`
- `POST /jobs` (body: `{name, description?, recipients[]}`)
- `POST /jobs/{job_id}/run`
- `GET /jobs/{job_id}/runs?limit=&offset=`
- `GET /job_runs?job_id=&limit=&offset=`

SMTP is optional; if not configured, emails are skipped with a log message.


---

## Security & Auth
- JWT-based auth (HS256). Set `JWT_SECRET` in production.
- All endpoints except `/health` and `/auth/login` require `Authorization: Bearer <token>`.
- CORS is restricted via `CORS_ALLOW_ORIGINS` (comma-separated). Default allows `*` for dev.

## Minimal UI Console
- Served from `ui/dist/` (via Nginx in `ui` service).
- Login (admin/admin on first run), list jobs, trigger runs, view recent runs.
- API proxied under `/api/*` and `/auth/*` by Nginx.



---

## Configuration
Place your settings under `config/`:
- `.env.sample` → copy to `.env` for environment variables (security, DB, email, CORS)
- `settings.yml` → runtime flags (mock vs live, seeding hints, email toggles)

Auth options:
- **JWT** (default): obtain a token via `POST /auth/login` and send `Authorization: Bearer <token>`
- **API Key**: set `API_KEY` in `.env` and send header `X-API-Key: <value>` to access protected endpoints

Change password:
```
POST /auth/change_password?old_password=...&new_password=...
Authorization: Bearer <token>
```


---

## New Security & Ops Features
- **Role-based access**: `admin` and `viewer`. Admin required for mutating actions (create job, run job).
- **Password reset via email token**:
  - `POST /auth/request_reset?username=<name>` → sends token by email
  - `POST /auth/reset_password?token=<token>&new_password=<pwd>`
- **API Key support**: set `API_KEY` in `.env`, send `X-API-Key` header.
- **Metrics dashboard endpoints**:
  - `GET /metrics/summary?n=10` → last *n* runs per job + success rates
  - `GET /metrics/job/{job_id}?n=25` → detailed recent runs for a job



### Default seeded users (dev)
- **admin** / **admin** — role: admin — email: from `SEED_ADMIN_EMAIL` (default `admin@example.com`)
- **viewer** / **viewer** — role: viewer — email: from `SEED_VIEWER_EMAIL` (default `viewer@example.com`)

The UI console now includes a **Metrics Summary** panel (last N runs per job, success rates).


### Admin Endpoints (Users & Jobs)
- `GET /users` — list users (admin)
- `POST /users` — create user (admin) `{username,email,password,role,is_active}`
- `PATCH /users/{id}` — update email/password/role/is_active (admin)
- `DELETE /users/{id}` — delete user (admin)
- `DELETE /jobs/{id}` — delete a job and its runs (admin)


### Job management & export
- `PATCH /jobs/{id}` — update job `description`, `recipients`, `is_active`
- `GET /jobs/{id}/export/csv` — download latest archived CSV (run the job first)
- `GET /jobs/{id}/export/pdf` — download latest archived PDF
