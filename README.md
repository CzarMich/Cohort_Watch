# Cohort_Watch

**Cohort_Watch** is an open-source framework for **rapid cohort monitoring and infection surveillance**.  
It enables clinicians, researchers, and infection control teams to quickly define patient cohorts, run parameterized queries, and receive daily/near real-time updates in structured formats (CSV, PDF, API, email).

---

## ✨ Features

- **Multi-job orchestration**
  - Define multiple cohort jobs with flexible parameters.
  - Persisted in database (`jobs`, `job_runs`).
- **Flexible backends**
  - Runs against **Postgres** or **SQLite** (dev).
  - Queries can be backed by **openEHR AQL** or **mock mode**.
- **Authentication & Roles**
  - **JWT** login and optional **API Key**.
  - Role-based access: `admin` (full control), `viewer` (read-only).
- **Emailing**
  - SMTP integration with TLS/SSL.
  - Automated delivery of **CSV** + **PDF** attachments.
  - Password reset tokens via email.
- **Metrics**
  - Run history stored in DB.
  - Per-job success rates and last runs accessible via API and UI.
- **Admin Tools**
  - User CRUD (create, update, delete).
  - Job creation, editing, and deletion.
  - Export latest CSV/PDF of any job.
- **Web UI**
  - Tailwind-based, tabbed console.
  - Jobs, Runs, Metrics, and Users management.
  - Inline editing and export actions.

---

## 🏗️ Architecture

- **API**: [FastAPI](https://fastapi.tiangolo.com/) backend for auth, jobs, runs, exports
- **DB**: PostgreSQL (production) or SQLite (development)
- **Engine**: Executes AQL/Mock queries → CSV + PDF
- **Email**: SMTP with attachments
- **UI**: Nginx-served Tailwind dashboard

![Architecture Diagram](docs/architecture.png)

---

## 🚀 Quickstart (Docker Compose)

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
```

- **UI:** http://localhost:8090/  
- **API:** http://localhost:8000/docs

---

## 🔑 Authentication

- **JWT Login**: `POST /auth/login` → `{username,password}`  
  Use header: `Authorization: Bearer <token>`
- **API Key (read-only)**: header `X-API-Key: <your-api-key>`
- **Password Reset Flow**:
  - `POST /auth/request_reset?username=...`
  - `POST /auth/reset_password?token=...&new_password=...`

---

## 📊 Key Endpoints

**Jobs**
- `POST /jobs` – create new job
- `PATCH /jobs/{id}` – update description, recipients, active flag
- `DELETE /jobs/{id}` – delete job + runs
- `POST /jobs/{id}/run` – run job
- `GET /jobs/{id}/export/csv|pdf` – download latest results

**Runs & Metrics**
- `GET /jobs/{id}/runs`
- `GET /job_runs`
- `GET /metrics/summary`
- `GET /metrics/job/{id}`

**Users (admin)**
- `GET /users`
- `POST /users`
- `PATCH /users/{id}`
- `DELETE /users/{id}`

---

## 🧑‍💻 Development (local, no Docker)

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
export DB_URL=sqlite:///cohort_watch.db
uvicorn cohort_watch.api:app --reload
```

---

## 📜 License

MIT License — see [LICENSE](LICENSE).
