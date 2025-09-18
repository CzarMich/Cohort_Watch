SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id SERIAL PRIMARY KEY,
  username TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('admin','editor','viewer')) DEFAULT 'viewer',
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS invitations (
  id SERIAL PRIMARY KEY,
  email TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('admin','editor','viewer')),
  token TEXT UNIQUE NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  used BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS jobs (
  name TEXT PRIMARY KEY,
  enabled BOOLEAN NOT NULL DEFAULT TRUE,
  engine TEXT NOT NULL DEFAULT 'openehr',
  interval_minutes INTEGER NOT NULL DEFAULT 60
);

CREATE TABLE IF NOT EXISTS job_queries (
  id SERIAL PRIMARY KEY,
  job_name TEXT NOT NULL REFERENCES jobs(name) ON DELETE CASCADE,
  label TEXT,
  aql_template TEXT NOT NULL,
  order_index INTEGER NOT NULL DEFAULT 0,
  active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS sent_reports (
  id SERIAL PRIMARY KEY,
  job_name TEXT NOT NULL,
  run_timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  email_to TEXT,
  subject TEXT,
  csv_path TEXT,
  pdf_path TEXT,
  row_count INTEGER,
  csv_sha256 TEXT,
  pdf_sha256 TEXT,
  status TEXT NOT NULL DEFAULT 'sent'
);
"""
