# Cohort_Watch – System Overview (Publication)

## Purpose
Cohort_Watch enables **rapid infection surveillance** by executing parameterized queries over clinical data (openEHR AQL) and delivering actionable summaries to clinicians and researchers. It bridges the gap between ad-hoc cohort requests and heavy dashboard/data-warehouse solutions.

## Implementation
- **Backend**: FastAPI with JWT/API-key auth; roles: admin/viewer.
- **Persistence**: SQLite (dev) or Postgres (prod). Tables: `users(email, role)`, `jobs`, `job_runs`, `password_resets`.
- **Execution**: AQL/Mock engine; outputs CSV and a one-page PDF summary per run.
- **Reporting**: SMTP email with attachments; exports available via API.
- **Observability**: Per-run metrics persisted; summary endpoints power an in-app metrics panel.

## Current Capabilities
- Multi-job scheduling/execution (manual trigger via API/UI).
- Admin UI for creating, editing, deleting jobs and managing users.
- Metrics panel summarizing recent runs and success rates.
- Password reset via email token; change-password endpoint.
- Export latest CSV/PDF artifacts for each job.

## Deployment
- Docker Compose with **Postgres 16** and Nginx static UI.
- Single environment file under `config/.env` (sample provided).

## Extensibility
- Alert logic (thresholds/anomalies), FHIR export, and richer dashboards can be added without altering core abstractions.
