# Cohort_Watch

Cohort_Watch is a lightweight, extensible framework for **rapid cohort monitoring and infection surveillance**.  
It combines openEHR AQL queries, structured job management, and automated reporting to deliver **real-time insights** to clinicians and researchers without requiring a full data warehouse or dashboard deployment.

---

## ✨ Features

- **Multi-job execution**  
  Define and run multiple cohort queries in parallel, each with its own schedule, query, and reporting configuration.

- **Database-driven configuration**  
  Job state, metrics, and configuration are stored in a database (SQLite/Postgres).  
  - `jobs` → job definitions  
  - `job_state` → last run timestamps and execution control  
  - `job_metrics` → runtime metrics (execution time, results count, errors)  

- **Mock & live data modes**  
  - **Live mode**: run queries directly against an openEHR CDR.  
  - **Mock mode**: run queries from local JSON files (useful for testing or environments without a CDR).  

- **AQL integration**  
  Supports dynamically parameterized AQL queries with placeholders for `last_run_time` and `end_run_time`.

- **Automated email output**  
  Results can be sent to clinicians and researchers via email (CSV/PDF support planned).  
  Email templates are fully configurable in YAML.

- **Metrics & logging**  
  - Centralized logging with configurable verbosity.  
  - Daily log rotation with automatic cleanup (30-day retention).  
  - Metrics captured per job run (success, error count, execution duration, etc.).

- **Extensible architecture**  
  Designed to support:  
  - Threshold-based **alerting**  
  - **FHIR resource generation** (for interoperability)  
  - **Dashboard visualisation** and job management interface  

---

## 📂 Project Structure

```
Cohort_Watch/
│
├── src/
│   ├── main.py              # Entry point, orchestrates job execution
│   ├── config.py            # Loads .env and YAML settings
│   ├── utils/
│   │   ├── db/
│   │   │   ├── connection.py   # Database connection (SQLite/Postgres)
│   │   │   ├── jobs.py         # Job table helpers
│   │   │   ├── state.py        # Job state management
│   │   │   └── metrics.py      # Metrics logging
│   │   └── email.py            # Email sending utilities
│   └── ...
│
├── config/
│   ├── settings.yml         # Global + job-level configuration
│   ├── .env                 # Environment variables (DB, email, etc.)
│   └── ...
│
├── data/
│   └── mock/openehr_results.json  # Example mock dataset
│
├── init_db.py               # Script to initialize and seed DB
└── README.md                # Project documentation
```

---

## ⚙️ Configuration

### Environment (`config/.env`)
Defines DB connection and email server:

```
DB_TYPE=sqlite
DB_PATH=application.db

EMAIL_HOST=smtp.mailserver.com
EMAIL_PORT=587
EMAIL_USER=user@example.com
EMAIL_PASSWORD=secret
```

### Global Settings (`config/settings.yml`)
Controls runtime behavior:

```yaml
mock_mode: true
logging:
  verbose: true

email:
  sender: cohortwatch@example.com
  recipients:
    - doctor@example.com
    - researcher@example.org
```

### Jobs (DB-driven)
Jobs are stored in the `jobs` table and can be inserted/updated via `init_db.py` or directly in the DB.  
Each job contains:
- Name & description  
- AQL query template  
- Interval (hours/minutes)  
- Recipients for results  

---

## 🚀 How It Works

1. **Startup**  
   - `init_db.py` ensures required tables (`jobs`, `job_state`, `job_metrics`) are created and seeded.  

2. **Job Execution**  
   - `main.py` loads job definitions from the DB.  
   - Each job retrieves its `last_run_time` from `job_state`.  
   - AQL queries are parameterized with `last_run_time` and `end_run_time`.  

3. **Query Execution**  
   - In **live mode**, queries run against an openEHR CDR.  
   - In **mock mode**, results are loaded from JSON in `/data/mock/`.  

4. **Metrics Logging**  
   - Execution results (success/failure, counts, runtime) are written to `job_metrics`.  

5. **Email Reporting**  
   - Results are formatted and emailed using templates defined in YAML.  

---

## 🔮 Roadmap

- [ ] Add **alert logic** (thresholds, anomaly detection).  
- [ ] Support **CSV/PDF reporting** in email attachments.  
- [ ] Generate **FHIR resources** (Condition, Procedure, etc.) from cohort results.  
- [ ] Web-based **dashboard** for job management and visualisation.  
- [ ] Role-based access control for clinician/researcher logins.  

---

## 📄 License

MIT License – open for research and innovation.  

---

## 🧑‍💻 Authors

Developed by [Michael Anywar](https://www.alpamax.eu) and collaborators under the **Cohort_Watch** initiative.
