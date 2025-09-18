
---

# 📄 System_Overview.md (for publication)

```markdown
# Cohort_Watch – System Overview

## Motivation
Rapid identification and continuous monitoring of clinical cohorts is vital for **infection control, patient safety, and research responsiveness**. Traditional dashboards and data warehouses are valuable but slow to implement. **Cohort_Watch** addresses this gap by enabling **lightweight, configurable, and rapid deployment** of cohort monitoring pipelines.

## Core Concept
Cohort_Watch is a **job-based system**:  
- Each **job** defines a cohort query (e.g., patients with infection X).  
- Executions (**job runs**) query the clinical data repository (e.g., openEHR, Postgres), transform results into **CSV/PDF**, and optionally email them to recipients.  
- Jobs and runs are tracked in a database with metrics and export capabilities.

## System Components
1. **Backend (FastAPI)**
   - Auth (JWT + API Key).
   - Job orchestration (create, run, edit, delete).
   - Run tracking + metrics APIs.
   - Export of latest CSV/PDF.
2. **Database**
   - `users(email, role)` – with admin/viewer roles and reset tokens.
   - `jobs` – definitions of monitored cohorts.
   - `job_runs` – execution logs, results, status.
   - `password_resets` – tokenized reset flow.
3. **Execution Engine**
   - Supports **mock data** (dev) and **openEHR AQL** (prod).
   - Converts to **CSV** and generates one-page **PDF summaries**.
4. **Email Subsystem**
   - SMTP with TLS/SSL.
   - Sends job results as attachments.
   - Sends password reset tokens.
5. **Web UI**
   - Tailwind CSS–based interface.
   - Tabs for Jobs, Runs, Metrics, Users.
   - Inline editing, job creation, exports, and user management.

## Workflow
1. Admin creates a job (define cohort + recipients).
2. A job is run (manual trigger).
3. Engine executes query → CSV + PDF.
4. Results are **archived** + **emailed**.
5. Job run logged in DB; metrics updated.
6. Users can browse/export latest results or inspect history.

## Deployment
- **Production**: Docker Compose with Postgres + FastAPI + Nginx (UI).  
- **Development**: SQLite backend, run via `uvicorn`.

## Extensibility
- Planned enhancements:
  - Alerting logic (thresholds, anomalies).
  - FHIR export endpoints.
  - Dashboard with richer visualization.

## Target Audience
- Hospital infection control teams.
- Clinical researchers needing daily cohort monitoring.
- Digital health ecosystems with openEHR/FHIR infrastructures.

---
