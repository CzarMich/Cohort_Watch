from fastapi import FastAPI, HTTPException, Depends, Body, Path, Response
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.background import BackgroundScheduler
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
from datetime import datetime
import os, csv, io

from .db import conn
from .schema import SCHEMA
from .auth import create_token, require_role, seed_default_admin, hash_password, verify_password
from .engines import run_aql, to_csv_bytes, pdf_summary_bytes, sha256
from .emailing import send_with_attachments

app = FastAPI(title="Cohort_Watch API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

scheduler = BackgroundScheduler()

# -------- schema init --------
def init_schema():
    with conn() as c:
        cu = c.cursor()
        cu.execute(SCHEMA)

# -------- auth models --------
class LoginIn(BaseModel):
    username: str
    password: str

# user registration / invites
class RegisterIn(BaseModel):
    username: EmailStr
    password: str = Field(min_length=6)
    invite_token: str | None = None

class CreateUserIn(BaseModel):
    username: EmailStr
    password: str = Field(min_length=6)
    role: str = Field(pattern="^(admin|editor|viewer)$")

class UpdateUserIn(BaseModel):
    role: Optional[str] = Field(default=None, pattern="^(admin|editor|viewer)$")
    new_password: Optional[str] = Field(default=None, min_length=6)

class InviteCreateIn(BaseModel):
    email: EmailStr
    role: str = Field(default="viewer", pattern="^(admin|editor|viewer)$")
    ttl_hours: int = 24

# jobs/queries models
class JobCreate(BaseModel):
    name: str = Field(min_length=3)
    interval_minutes: int = Field(ge=1, le=24*60)
    enabled: bool = True
    engine: str = "openehr"

class JobOut(BaseModel):
    name: str
    interval_minutes: int
    enabled: bool
    engine: str

class QueryCreate(BaseModel):
    label: str | None = None
    aql_template: str = Field(min_length=3)

class QueryOut(BaseModel):
    id: int
    job_name: str
    label: str | None
    aql_template: str
    order_index: int
    active: bool

class JobsPage(BaseModel):
    total: int
    items: List[JobOut]

class QueriesPage(BaseModel):
    total: int
    items: List[QueryOut]

class JobUpdate(BaseModel):
    new_name: Optional[str] = Field(default=None, min_length=3)
    interval_minutes: Optional[int] = Field(default=None, ge=1, le=24*60)
    enabled: Optional[bool] = None
    engine: Optional[str] = None

class QueryUpdate(BaseModel):
    label: Optional[str] = None
    aql_template: Optional[str] = None
    order_index: Optional[int] = Field(default=None, ge=0)
    active: Optional[bool] = None

def _paginate(cu, count_sql: str, data_sql: str, params: tuple, limit: int, offset: int, cols: list[str]):
    cu.execute(count_sql, params)
    total = cu.fetchone()[0]
    cu.execute(data_sql + " LIMIT %s OFFSET %s", params + (limit, offset))
    items = [dict(zip(cols, r)) for r in cu.fetchall()]
    return total, items

# -------- startup --------
@app.on_event('startup')
def on_startup():
    init_schema(); seed_default_admin()
    # schedule existing enabled jobs
    with conn() as c:
        cu=c.cursor(); cu.execute('SELECT name, interval_minutes, enabled FROM jobs')
        for name, interval, enabled in cu.fetchall():
            if enabled:
                _register_scheduler_job(name, interval)
    scheduler.start()

@app.get('/health')
def health(): return {"ok": True, "scheduler_running": scheduler.running}

# -------- auth endpoints --------
@app.post('/auth/login')
def login(body: LoginIn):
    with conn() as c:
        cu = c.cursor()
        cu.execute("SELECT id, password_hash, role, is_active FROM users WHERE username=%s", (body.username.lower(),))
        r = cu.fetchone()
        if not r: raise HTTPException(401, "Invalid credentials")
        uid, ph, role, active = r
        if not active: raise HTTPException(403, "Account disabled")
        if not verify_password(body.password, ph): raise HTTPException(401, "Invalid credentials")
        token = create_token({"username": body.username.lower(), "role": role})
        return {"access_token": token, "token_type": "bearer", "username": body.username.lower(), "role": role}

# Invitation helpers
from datetime import timedelta
import secrets
def create_invite(email: str, role: str = "viewer", ttl_hours: int = 24) -> str:
    token = secrets.token_urlsafe(32)
    exp = datetime.utcnow() + timedelta(hours=ttl_hours)
    with conn() as c:
        cu = c.cursor()
        cu.execute("INSERT INTO invitations(email, role, token, expires_at) VALUES (%s,%s,%s,%s)", (email.lower(), role, token, exp))
    return token

def consume_invite(token: str):
    with conn() as c:
        cu = c.cursor()
        cu.execute("SELECT email, role, expires_at, used FROM invitations WHERE token=%s", (token,))
        r = cu.fetchone()
        if not r: return None
        email, role, exp, used = r
        if used or exp < datetime.utcnow(): return None
        cu.execute("UPDATE invitations SET used=TRUE WHERE token=%s", (token,))
    return {"email": email, "role": role}

@app.post('/auth/invite', dependencies=[Depends(require_role('admin'))])
def invite_create(body: InviteCreateIn):
    tok = create_invite(body.email, body.role, body.ttl_hours)
    return {"ok": True, "invite_token": tok}

@app.post('/auth/register')
def register(body: RegisterIn):
    invite_required = True
    role = "viewer"
    if invite_required:
        payload = consume_invite(body.invite_token or "")
        if not payload: raise HTTPException(400, "Invalid or expired invite token")
        username = payload["email"].lower(); role = payload["role"]
    else:
        username = body.username.lower()
    with conn() as c:
        cu=c.cursor()
        try:
            cu.execute("INSERT INTO users(username,password_hash,role) VALUES (%s,%s,%s) RETURNING id",
                       (username, hash_password(body.password), role))
            uid = cu.fetchone()[0]
        except Exception as e:
            raise HTTPException(400, f"Cannot create user: {e}")
    token = create_token({"username": username, "role": role})
    return {"ok": True, "user_id": uid, "username": username, "role": role, "access_token": token, "token_type": "bearer"}

# -------- users (admin) --------
@app.get('/users', dependencies=[Depends(require_role('admin'))])
def users_list():
    with conn() as c:
        cu=c.cursor(); cu.execute("SELECT id, username, role, is_active, created_at FROM users ORDER BY id ASC")
        cols=["id","username","role","is_active","created_at"]; return [dict(zip(cols,r)) for r in cu.fetchall()]

@app.post('/users', dependencies=[Depends(require_role('admin'))])
def users_create(body: CreateUserIn):
    with conn() as c:
        cu=c.cursor()
        try:
            cu.execute("INSERT INTO users(username,password_hash,role) VALUES (%s,%s,%s) RETURNING id",
                       (body.username.lower(), hash_password(body.password), body.role))
            uid = cu.fetchone()[0]; return {"ok": True, "user_id": uid}
        except Exception as e:
            raise HTTPException(400, f"Cannot create user: {e}")

@app.patch('/users/{user_id}', dependencies=[Depends(require_role('admin'))])
def users_update(user_id: int, body: UpdateUserIn = Body(...)):
    with conn() as c:
        cu=c.cursor()
        if body.role is not None:
            cu.execute("UPDATE users SET role=%s WHERE id=%s", (body.role, user_id))
        if body.new_password is not None:
            cu.execute("UPDATE users SET password_hash=%s WHERE id=%s", (hash_password(body.new_password), user_id))
    return {"ok": True}

# -------- job scheduler helpers --------
def _register_scheduler_job(name: str, interval_minutes: int):
    try:
        scheduler.add_job(run_job_send_email, 'interval', minutes=interval_minutes, args=[name],
                          id=f"job:{name}", replace_existing=True, coalesce=True, max_instances=1, misfire_grace_time=60)
    except Exception as e:
        print(f"[scheduler] failed to (re)register job {name}: {e}")

def run_job_send_email(job_name: str):
    # Pull active queries
    with conn() as c:
        cu=c.cursor()
        cu.execute("SELECT label, aql_template FROM job_queries WHERE job_name=%s AND active=TRUE ORDER BY order_index ASC, id ASC", (job_name,))
        qs = cu.fetchall()
    if not qs:
        print(f"[runner] No active queries for job {job_name}"); return

    # For demo: either run engine or read MOCK_DATA_PATH to generate CSV/PDF
    mock_path = os.getenv("MOCK_DATA_PATH")
    rows = []
    if mock_path and os.path.exists(mock_path):
        with open(mock_path, 'r', newline='') as f:
            reader = csv.reader(f); headers = next(reader, None)
            for r in reader: rows.append(tuple(r))
        csv_bytes = open(mock_path,'rb').read()
        row_count = len(rows)
    else:
        # Execute first query only for demo
        label, aql = qs[0]
        rows = run_aql(aql)
        headers = ["patient_id","code","onset"] if rows else []
        csv_bytes = to_csv_bytes(rows, headers=headers)
        row_count = len(rows)

    # PDF summary
    pdf_bytes = pdf_summary_bytes(f"{job_name} — Summary", row_count)

    # Archive paths
    today = datetime.utcnow().strftime('%Y-%m-%d')
    base_dir = os.getenv("ARCHIVE_PATH", "/app/storage/archive")
    os.makedirs(os.path.join(base_dir, today), exist_ok=True)
    csv_name = f"{job_name.replace(' ','_')}__{qs[0][0] if qs else 'query'}.csv"
    pdf_name = f"{job_name.replace(' ','_')}__summary.pdf"
    csv_path = os.path.join(base_dir, today, csv_name)
    pdf_path = os.path.join(base_dir, today, pdf_name)
    with open(csv_path,'wb') as f: f.write(csv_bytes)
    with open(pdf_path,'wb') as f: f.write(pdf_bytes)

    # Email (test mode logs only)
    subject = f"[Cohort Watch] {job_name} – {today}"
    ok = send_with_attachments([os.getenv("EMAIL_FROM","alerts@example.com")], subject, [
        (csv_name, csv_bytes, 'text/csv'),
        (pdf_name, pdf_bytes, 'application/pdf'),
    ])

    # Provenance log
    from hashlib import sha256 as _h
    csv_hash = _h(csv_bytes).hexdigest()
    pdf_hash = _h(pdf_bytes).hexdigest()
    with conn() as c:
        cu=c.cursor()
        cu.execute("""            INSERT INTO sent_reports(job_name, email_to, subject, csv_path, pdf_path, row_count, csv_sha256, pdf_sha256, status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (job_name, os.getenv("EMAIL_FROM","alerts@example.com"), subject, csv_path, pdf_path, row_count, csv_hash, pdf_hash, 'sent' if ok else 'failed'))

# -------- jobs & queries endpoints (CRUD + pagination) --------
@app.get("/api/jobs", response_model=JobsPage, dependencies=[Depends(require_role('viewer','editor','admin'))])
def list_jobs(limit: int = 50, offset: int = 0, q: str | None = None):
    limit = max(1, min(limit, 500)); offset = max(0, offset)
    where = "" if not q else " WHERE name ILIKE %s OR engine ILIKE %s "
    params = tuple() if not q else (f"%{q}%", f"%{q}%")
    with conn() as c:
        cu=c.cursor()
        total, items = _paginate(cu, f"SELECT COUNT(*) FROM jobs{where}", f"SELECT name, interval_minutes, enabled, engine FROM jobs{where} ORDER BY name ASC", params, limit, offset, ["name","interval_minutes","enabled","engine"])
    return {"total": total, "items": items}

@app.post("/api/jobs", response_model=JobOut, dependencies=[Depends(require_role('editor','admin'))])
def create_job(body: JobCreate):
    with conn() as c:
        cu=c.cursor()
        cu.execute("""            INSERT INTO jobs(name, enabled, engine, interval_minutes)
            VALUES (%s,%s,%s,%s)
            ON CONFLICT (name) DO UPDATE SET
              enabled=EXCLUDED.enabled,
              engine=EXCLUDED.engine,
              interval_minutes=EXCLUDED.interval_minutes
            RETURNING name, interval_minutes, enabled, engine
        """, (body.name, body.enabled, body.engine, body.interval_minutes))
        row = cu.fetchone()
    if row[2]: _register_scheduler_job(row[0], row[1])
    return {"name": row[0], "interval_minutes": row[1], "enabled": row[2], "engine": row[3]}

@app.post("/api/jobs/{job_name}/run-now", dependencies=[Depends(require_role('editor','admin'))])
def run_job_now(job_name: str):
    with conn() as c:
        cu=c.cursor(); cu.execute("SELECT name FROM jobs WHERE name=%s", (job_name,))
        if not cu.fetchone(): raise HTTPException(404, "Job not found")
    run_job_send_email(job_name)
    return {"ok": True}

@app.patch("/api/jobs/{job_name}", response_model=JobOut, dependencies=[Depends(require_role('editor','admin'))])
def update_job(job_name: str, body: 'JobUpdate'):
    with conn() as c:
        cu=c.cursor()
        cu.execute("SELECT name, interval_minutes, enabled, engine FROM jobs WHERE name=%s", (job_name,))
        row = cu.fetchone()
        if not row: raise HTTPException(404, "Job not found")
        name, interval, enabled, engine = row
        if body.new_name and body.new_name != name:
            cu.execute("SELECT 1 FROM jobs WHERE name=%s", (body.new_name,))
            if cu.fetchone(): raise HTTPException(400, "new_name already exists")
            cu.execute("UPDATE jobs SET name=%s WHERE name=%s", (body.new_name, name))
            cu.execute("UPDATE job_queries SET job_name=%s WHERE job_name=%s", (body.new_name, name))
            try: scheduler.remove_job(f"job:{name}")
            except Exception: pass
            name = body.new_name
        if body.interval_minutes is not None:
            interval = body.interval_minutes; cu.execute("UPDATE jobs SET interval_minutes=%s WHERE name=%s", (interval, name))
        if body.enabled is not None:
            enabled = body.enabled; cu.execute("UPDATE jobs SET enabled=%s WHERE name=%s", (enabled, name))
        if body.engine is not None:
            engine = body.engine; cu.execute("UPDATE jobs SET engine=%s WHERE name=%s", (engine, name))
    if enabled: _register_scheduler_job(name, interval)
    else:
        try: scheduler.remove_job(f"job:{name}")
        except Exception: pass
    return {"name": name, "interval_minutes": interval, "enabled": enabled, "engine": engine}

@app.delete("/api/jobs/{job_name}", dependencies=[Depends(require_role('editor','admin'))])
def delete_job(job_name: str):
    with conn() as c:
        cu=c.cursor()
        cu.execute("SELECT 1 FROM jobs WHERE name=%s", (job_name,))
        if not cu.fetchone(): raise HTTPException(404, "Job not found")
        cu.execute("DELETE FROM job_queries WHERE job_name=%s", (job_name,))
        cu.execute("DELETE FROM jobs WHERE name=%s", (job_name,))
    try: scheduler.remove_job(f"job:{job_name}")
    except Exception: pass
    return {"ok": True}

@app.get("/api/jobs/{job_name}/queries", response_model=QueriesPage, dependencies=[Depends(require_role('viewer','editor','admin'))])
def list_job_queries(job_name: str, limit: int = 100, offset: int = 0, q: str | None = None):
    limit = max(1, min(limit, 1000)); offset = max(0, offset)
    where_core = " WHERE job_name=%s "
    like = "" if not q else " AND (COALESCE(label,'') ILIKE %s OR aql_template ILIKE %s) "
    params = (job_name,) if not q else (job_name, f"%{q}%", f"%{q}%")
    with conn() as c:
        cu=c.cursor()
        total, items = _paginate(cu,
            f"SELECT COUNT(*) FROM job_queries{where_core}{like}",
            f"SELECT id, job_name, label, aql_template, order_index, active FROM job_queries{where_core}{like} ORDER BY order_index ASC, id ASC",
            params, limit, offset, ["id","job_name","label","aql_template","order_index","active"]
        )
    return {"total": total, "items": items}

@app.post("/api/jobs/{job_name}/queries", response_model=QueryOut, dependencies=[Depends(require_role('editor','admin'))])
def add_job_query(job_name: str, body: QueryCreate):
    with conn() as c:
        cu=c.cursor()
        cu.execute("SELECT name FROM jobs WHERE name=%s", (job_name,))
        if not cu.fetchone(): raise HTTPException(404, "Job not found")
        cu.execute("SELECT COALESCE(MAX(order_index), -1) + 1 FROM job_queries WHERE job_name=%s", (job_name,))
        next_idx = cu.fetchone()[0]
        cu.execute("""            INSERT INTO job_queries(job_name, label, aql_template, order_index, active)
            VALUES (%s,%s,%s,%s,TRUE)
            RETURNING id, job_name, label, aql_template, order_index, active
        """, (job_name, body.label, body.aql_template, next_idx))
        r = cu.fetchone()
    cols=["id","job_name","label","aql_template","order_index","active"]; return dict(zip(cols, r))

@app.patch("/api/jobs/{job_name}/queries/{query_id}", response_model=QueryOut, dependencies=[Depends(require_role('editor','admin'))])
def update_job_query(job_name: str, query_id: int, body: QueryUpdate):
    with conn() as c:
        cu=c.cursor()
        cu.execute("SELECT id, job_name, label, aql_template, order_index, active FROM job_queries WHERE id=%s AND job_name=%s", (query_id, job_name))
        r = cu.fetchone()
        if not r: raise HTTPException(404, "Query not found")
        id_, job_name, label, aql, idx, active = r
        if body.label is not None:
            label = body.label; cu.execute("UPDATE job_queries SET label=%s WHERE id=%s", (label, id_))
        if body.aql_template is not None:
            aql = body.aql_template; cu.execute("UPDATE job_queries SET aql_template=%s WHERE id=%s", (aql, id_))
        if body.order_index is not None:
            idx = body.order_index; cu.execute("UPDATE job_queries SET order_index=%s WHERE id=%s", (idx, id_))
        if body.active is not None:
            active = body.active; cu.execute("UPDATE job_queries SET active=%s WHERE id=%s", (active, id_))
    return {"id": id_, "job_name": job_name, "label": label, "aql_template": aql, "order_index": idx, "active": active}

@app.delete("/api/jobs/{job_name}/queries/{query_id}", dependencies=[Depends(require_role('editor','admin'))])
def delete_job_query(job_name: str, query_id: int):
    with conn() as c:
        cu=c.cursor()
        cu.execute("DELETE FROM job_queries WHERE id=%s AND job_name=%s", (query_id, job_name))
        if cu.rowcount == 0: raise HTTPException(404, "Query not found")
    return {"ok": True}

# -------- sent reports (list + downloads) --------
@app.get('/api/sent_reports', dependencies=[Depends(require_role('viewer','editor','admin'))])
def list_sent_reports():
    with conn() as c:
        cu=c.cursor()
        cu.execute("SELECT id, job_name, run_timestamp, email_to, subject, csv_path, pdf_path, row_count, csv_sha256, pdf_sha256, status FROM sent_reports ORDER BY id DESC LIMIT 200")
        cols=["id","job_name","run_timestamp","email_to","subject","csv_path","pdf_path","row_count","csv_sha256","pdf_sha256","status"]
        return [dict(zip(cols,r)) for r in cu.fetchall()]

@app.get('/api/sent_reports/{report_id}/download')
def download_report(report_id: int, type: str = 'csv'):
    with conn() as c:
        cu=c.cursor()
        cu.execute("SELECT csv_path, pdf_path FROM sent_reports WHERE id=%s", (report_id,))
        r = cu.fetchone()
        if not r: raise HTTPException(404, "Report not found")
        csv_path, pdf_path = r
    path = csv_path if type=='csv' else pdf_path
    if not os.path.exists(path): raise HTTPException(404, "File not found")
    data = open(path, 'rb').read()
    media = 'text/csv' if type=='csv' else 'application/pdf'
    return Response(content=data, media_type=media, headers={'Content-Disposition': f'attachment; filename="{os.path.basename(path)}"'})
