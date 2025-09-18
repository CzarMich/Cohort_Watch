# Cohort_Watch – System Overview

## Purpose
Cohort_Watch was developed as a **rapid infection surveillance framework** to support clinicians and researchers in monitoring patient cohorts. The system is designed as a lightweight alternative to comprehensive dashboards or data warehouses, enabling timely delivery of cohort data in clinical and research settings.

---

## Architecture
Cohort_Watch is implemented as a modular ETL pipeline with the following core components:

1. **Configuration Management**  
   - Centralized configuration using `.env` and YAML files.  
   - Supports global settings, job-specific parameters, and mock/live data modes.  

2. **Database Layer**  
   - SQLite or PostgreSQL backend.  
   - Key tables:  
     - `jobs` → job definitions (AQL query, schedule, recipients).  
     - `job_state` → execution state and timestamps.  
     - `job_metrics` → performance metrics (execution time, error counts, results).  

3. **Job Execution Engine**  
   - Multi-job execution with independent intervals.  
   - State-aware scheduling using `last_run_time` and `end_run_time`.  
   - Supports both real-time queries against openEHR CDRs and mock data testing.  

4. **Query Integration**  
   - Parameterized openEHR AQL queries.  
   - Placeholders for dynamic date ranges (start/end).  
   - Results handled as structured JSON records.  

5. **Reporting and Dissemination**  
   - Automated email output to clinicians and researchers.  
   - Configurable templates in YAML.  
   - CSV/PDF export planned.  

6. **Metrics and Logging**  
   - Centralized logging with configurable verbosity.  
   - Daily log rotation and automatic 30-day cleanup.  
   - Execution metrics stored in `job_metrics` for auditing and optimization.  

---

## Current Capabilities
- Multi-job configuration and scheduling.  
- Database-backed job management.  
- Mock/live data execution modes.  
- Automated email delivery of cohort results.  
- Runtime metrics collection and structured logging.  

---

## Future Extensions
- **Threshold-based alerting** for infection control.  
- **FHIR interoperability**, enabling export of results as FHIR resources.  
- **Dashboard visualisation** for monitoring and job administration.  
- **PDF/CSV reporting** for structured dissemination.  

---

## Summary
Cohort_Watch provides a flexible, lightweight, and extensible approach to rapid cohort monitoring. Its architecture ensures both robustness (through metrics and state management) and adaptability (through mock/live modes and configurable outputs), making it suitable for deployment in clinical research and infection control scenarios.
