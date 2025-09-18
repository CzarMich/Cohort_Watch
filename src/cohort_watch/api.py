from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
from datetime import datetime
import os

from .db import conn, DB_URL
from .schema import SCHEMA
from .auth import create_token, hash_password, verify_password, auth_dependency, require_role
from .engines import run_aql, to_csv_bytes, pdf_summary_bytes
from .emailing import send_with_attachments

APP_VERSION = os.getenv("APP_VERSION", "1.0.0")

app = FastAPI(title="Cohort_Watch API", version=APP_VERSION)

app.add_middleware(CORSMiddleware,
    allow_origins=os.getenv('CORS_ALLOW_ORIGINS','*').split(','),
    allow_credentials=True,
    allow_methods=['GET','POST','OPTIONS'],
    allow_headers=['Authorization','Content-Type']
)


def _exec_schema(cu):
    # sqlite has executescript; postgres does not. Try sqlite first, then split for pg.
    try:
        cu.executescript(SCHEMA)  # type: ignore[attr-defined]
    except Exception:
        for stmt in [s.strip() for s in SCHEMA.split(';') if s.strip()]:
            cu.execute(stmt)

def _seed_admin_and_job():
    with conn() as c:
        cu = c.cursor()
        _exec_schema(cu)
        # Seed admin
        try:
            cu.execute("SELECT COUNT(*) FROM users")
            if cu.fetchone()[0] == 0:
                cu.execute("INSERT INTO users(username, email, password_hash, role, is_active) VALUES (?,?,?,?,1)",
                           ("admin", os.getenv("SEED_ADMIN_EMAIL","admin@example.com"), hash_password("admin"), "admin"))
        except Exception as e:
            print("[WARN] Seeding admin failed:", e)
        # Seed viewer
        try:
            cu.execute("SELECT COUNT(*) FROM users WHERE role = ?", ("viewer",))
        except Exception:
            cu.execute("SELECT COUNT(*) FROM users WHERE role = %s", ("viewer",))
        row = cu.fetchone()
        if row and row[0] == 0:
            try:
                cu.execute("INSERT INTO users(username, email, password_hash, role, is_active) VALUES (?,?,?,?,1)",
                           ("viewer", os.getenv("SEED_VIEWER_EMAIL","viewer@example.com"), hash_password("viewer"), "viewer"))
            except Exception:
                cu.execute("INSERT INTO users(username, email, password_hash, role, is_active) VALUES (%s,%s,%s,%s,1)",
                           ("viewer", os.getenv("SEED_VIEWER_EMAIL","viewer@example.com"), hash_password("viewer"), "viewer"))
        # Seed a default job
        try:
            cu.execute("SELECT COUNT(*) FROM jobs")
            if cu.fetchone()[0] == 0:
                cu.execute("INSERT INTO jobs(name, description, recipients, is_active) VALUES (?,?,?,1)",
                           ("Diagnose_Mock_Job", "Mock job using local JSON results",
                            os.getenv("EMAIL_RECIPIENTS",""),))
        except Exception as e:
            print("[WARN] Seeding job failed:", e)

@app.on_event("startup")
def on_start():
    _seed_admin_and_job()

class LoginIn(BaseModel):
    username: str
    password: str

class JobIn(BaseModel):
    name: str = Field(..., example="Diagnose_Mock_Job")
    description: Optional[str] = None
    recipients: List[EmailStr] = []

@app.get('/health', tags=['system'])
def health():
    return {
        "ok": True,
        "db": DB_URL,
        "version": APP_VERSION,
        "time": datetime.utcnow().isoformat()+'Z'
    }

@app.post('/auth/login', tags=['auth'])

@app.post('/auth/change_password', tags=['auth'])
def change_password(old_password: str, new_password: str, user=auth_dependency):
    username = user.get('sub')
    if not username or username == 'api-key':
        raise HTTPException(400, "Cannot change password for API key auth")
    with conn() as c:
        cu = c.cursor()
        # Fetch current hash
        try:
            cu.execute("SELECT password_hash FROM users WHERE username = ?", (username.lower(),))
        except Exception:
            cu.execute("SELECT password_hash FROM users WHERE username = %s", (username.lower(),))
        row = cu.fetchone()
        if not row:
            raise HTTPException(404, "User not found")
        pw_hash = row[0]
        if not verify_password(old_password, pw_hash):
            raise HTTPException(401, "Old password incorrect")
        # Update to new hash
        new_hash = hash_password(new_password)
        try:
            cu.execute("UPDATE users SET password_hash=? WHERE username=?", (new_hash, username.lower()))
        except Exception:
            cu.execute("UPDATE users SET password_hash=%s WHERE username=%s", (new_hash, username.lower()))
    return {"status": "ok"}

def login(body: LoginIn):
    with conn() as c:
        cu = c.cursor()
        # Try sqlite param style first
        try:
            cu.execute("SELECT password_hash, role, is_active FROM users WHERE username = ?", (body.username.lower(),))
        except Exception:
            cu.execute("SELECT password_hash, role, is_active FROM users WHERE username = %s", (body.username.lower(),))
        row = cu.fetchone()
        if not row:
            raise HTTPException(401, "Invalid credentials")
        pw_hash, role, active = row
        if not active:
            raise HTTPException(403, "User inactive")
        if not verify_password(body.password, pw_hash):
            raise HTTPException(401, "Invalid credentials")
        return {"token": create_token(body.username, role)}

@app.post('/jobs', status_code=201, tags=['jobs'])
def create_job(job: JobIn, user=auth_dependency):
    require_role(user, ['admin'])
    with conn() as c:
        cu = c.cursor()
        recipients = ",".join(job.recipients or [])
        try:
            cu.execute("INSERT INTO jobs(name, description, recipients) VALUES (?,?,?)",
                       (job.name, job.description, recipients))
        except Exception:
            cu.execute("INSERT INTO jobs(name, description, recipients) VALUES (%s,%s,%s)",
                       (job.name, job.description, recipients))
    return {"status": "created", "name": job.name}

@app.get('/jobs', tags=['jobs'])
def list_jobs(user=auth_dependency):
    with conn() as c:
        cu = c.cursor()
        cu.execute("SELECT id, name, description, recipients, is_active FROM jobs ORDER BY id DESC")
        rows = cu.fetchall()
    return [{"id": r[0], "name": r[1], "description": r[2],
             "recipients": (r[3] or '').split(',') if r[3] else [],
             "is_active": bool(r[4])} for r in rows]

@app.get('/jobs/{job_id}/runs', tags=['runs'])
def list_job_runs(job_id: int, limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0), user=auth_dependency):
    with conn() as c:
        cu = c.cursor()
        try:
            cu.execute("SELECT id, started_at, finished_at, status, records, error FROM job_runs WHERE job_id=? ORDER BY id DESC LIMIT ? OFFSET ?",
                       (job_id, limit, offset))
        except Exception:
            cu.execute("SELECT id, started_at, finished_at, status, records, error FROM job_runs WHERE job_id=%s ORDER BY id DESC LIMIT %s OFFSET %s",
                       (job_id, limit, offset))
        rows = cu.fetchall()
    return [{"id": r[0], "started_at": r[1], "finished_at": r[2], "status": r[3], "records": r[4], "error": r[5]} for r in rows]

@app.get('/job_runs', tags=['runs'])
def list_runs(job_id: Optional[int] = None, limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0), user=auth_dependency):
    with conn() as c:
        cu = c.cursor()
        if job_id is None:
            cu.execute("SELECT id, job_id, started_at, finished_at, status, records, error FROM job_runs ORDER BY id DESC LIMIT ? OFFSET ?",
                       (limit, offset))
        else:
            cu.execute("SELECT id, job_id, started_at, finished_at, status, records, error FROM job_runs WHERE job_id=? ORDER BY id DESC LIMIT ? OFFSET ?",
                       (job_id, limit, offset))
        try:
            rows = cu.fetchall()
        except Exception:
            # Fallback for postgres param style
            if job_id is None:
                cu.execute("SELECT id, job_id, started_at, finished_at, status, records, error FROM job_runs ORDER BY id DESC LIMIT %s OFFSET %s",
                           (limit, offset))
            else:
                cu.execute("SELECT id, job_id, started_at, finished_at, status, records, error FROM job_runs WHERE job_id=%s ORDER BY id DESC LIMIT %s OFFSET %s",
                           (job_id, limit, offset))
            rows = cu.fetchall()
    return [{"id": r[0], "job_id": r[1], "started_at": r[2], "finished_at": r[3], "status": r[4], "records": r[5], "error": r[6]} for r in rows]

@app.post('/jobs/{job_id}/run', tags=['jobs'])
def run_job(job_id: int, user=auth_dependency):
    require_role(user, ['admin'])
    with conn() as c:
        cu = c.cursor()
        # Read job
        try:
            cu.execute("SELECT name, recipients FROM jobs WHERE id=?", (job_id,))
        except Exception:
            cu.execute("SELECT name, recipients FROM jobs WHERE id=%s", (job_id,))
        row = cu.fetchone()
        if not row:
            raise HTTPException(404, "Job not found")
        name, recipients = row
        start = datetime.utcnow().isoformat()+'Z'
        status = "ok"
        error = None
        try:
            records = run_aql(name)
            csv_bytes = to_csv_bytes(records)
            pdf_bytes = pdf_summary_bytes(records)
            # archive files
            import os, time
            os.makedirs('storage/archive', exist_ok=True)
            ts = datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
            csv_path = f'storage/archive/job{job_id}_{ts}.csv'
            pdf_path = f'storage/archive/job{job_id}_{ts}.pdf'
            open(csv_path,'wb').write(csv_bytes)
            open(pdf_path,'wb').write(pdf_bytes)
            send_with_attachments((recipients or '').split(',') if recipients else [],
                                  f"Cohort results: {name}", f"{len(records)} records",
                                  [(f"{name}_{ts}.csv", csv_bytes), (f"{name}_{ts}.pdf", pdf_bytes)])
            n_records = len(records)
        except Exception as e:
            status = "error"
            error = str(e)
            n_records = 0
        # Log run
        try:
            cu.execute("INSERT INTO job_runs(job_id, started_at, finished_at, status, records, error) VALUES (?,?,?,?,?,?)",
                       (job_id, start, datetime.utcnow().isoformat()+'Z', status, n_records, error))
        except Exception:
            cu.execute("INSERT INTO job_runs(job_id, started_at, finished_at, status, records, error) VALUES (%s,%s,%s,%s,%s,%s)",
                       (job_id, start, datetime.utcnow().isoformat()+'Z', status, n_records, error))
    return {"status": status, "records": n_records, "error": error}


# ===== Password reset flow =====
@app.post('/auth/request_reset', tags=['auth'])
def request_reset(username: str):  # lookup user's email and send token
    from secrets import token_urlsafe
    token = token_urlsafe(32)
    expires = (datetime.utcnow() + timedelta(hours=1)).isoformat()+'Z'
    with conn() as c:
        cu = c.cursor()
        # ensure user exists
        try:
            cu.execute("SELECT 1 FROM users WHERE username = ?", (username.lower(),))
        except Exception:
            cu.execute("SELECT 1 FROM users WHERE username = %s", (username.lower(),))
        if not cu.fetchone():
            # do not reveal user enumeration
            return {"status":"ok"}
        try:
            cu.execute("INSERT INTO password_resets(username, token, expires_at, used) VALUES (?,?,?,0)",
                       (username.lower(), token, expires))
        except Exception:
            cu.execute("INSERT INTO password_resets(username, token, expires_at, used) VALUES (%s,%s,%s,0)",
                       (username.lower(), token, expires))
    # email the token
    send_with_attachments(
        [os.getenv("EMAIL_RECIPIENTS","").split(",")[0] or ""],  # minimal recipient; in real use, look up user's email
        "Cohort_Watch password reset",
        f"Use this token to reset your password: {token} (expires in 1 hour)",
        []
    )
    return {"status":"ok"}

@app.post('/auth/reset_password', tags=['auth'])
def reset_password(token: str, new_password: str):
    now = datetime.utcnow().isoformat()+'Z'
    with conn() as c:
        cu = c.cursor()
        # fetch token
        try:
            cu.execute("SELECT username, expires_at, used FROM password_resets WHERE token = ?", (token,))
        except Exception:
            cu.execute("SELECT username, expires_at, used FROM password_resets WHERE token = %s", (token,))
        row = cu.fetchone()
        if not row:
            raise HTTPException(400, "Invalid token")
        username, expires_at, used = row
        if used:
            raise HTTPException(400, "Token already used")
        if expires_at < now:
            raise HTTPException(400, "Token expired")
        # update password
        new_hash = hash_password(new_password)
        try:
            cu.execute("UPDATE users SET password_hash=? WHERE username=?", (new_hash, username))
        except Exception:
            cu.execute("UPDATE users SET password_hash=%s WHERE username=%s", (new_hash, username))
        # mark used
        try:
            cu.execute("UPDATE password_resets SET used=1 WHERE token=?", (token,))
        except Exception:
            cu.execute("UPDATE password_resets SET used=1 WHERE token=%s", (token,))
    return {"status":"ok"}

# ===== Metrics endpoints =====
@app.get('/metrics/summary', tags=['metrics'])
def metrics_summary(n: int = 10, user=auth_dependency):
    # admin or viewer is fine
    with conn() as c:
        cu = c.cursor()
        # last N runs per job: get latest N from job_runs plus totals per job
        cu.execute("SELECT id, name FROM jobs ORDER BY id ASC")
        jobs = cu.fetchall()
        result = []
        for job_id, name in jobs:
            try:
                cu.execute("SELECT id, started_at, finished_at, status, records FROM job_runs WHERE job_id=? ORDER BY id DESC LIMIT ?", (job_id, n))
            except Exception:
                cu.execute("SELECT id, started_at, finished_at, status, records FROM job_runs WHERE job_id=%s ORDER BY id DESC LIMIT %s", (job_id, n))
            runs = cu.fetchall()
            total = len(runs)
            ok = sum(1 for r in runs if r[3]=='ok')
            result.append({
                "job_id": job_id,
                "name": name,
                "last_runs": [{"id": r[0], "started_at": r[1], "finished_at": r[2], "status": r[3], "records": r[4]} for r in runs],
                "count_ok": ok,
                "count_total": total,
                "success_rate": (ok/total if total else 0.0)
            })
    return {"jobs": result}

@app.get('/metrics/job/{job_id}', tags=['metrics'])
def metrics_job(job_id: int, n: int = 25, user=auth_dependency):
    with conn() as c:
        cu = c.cursor()
        try:
            cu.execute("SELECT id, started_at, finished_at, status, records, error FROM job_runs WHERE job_id=? ORDER BY id DESC LIMIT ?", (job_id, n))
        except Exception:
            cu.execute("SELECT id, started_at, finished_at, status, records, error FROM job_runs WHERE job_id=%s ORDER BY id DESC LIMIT %s", (job_id, n))
        rows = cu.fetchall()
    return [{"id": r[0], "started_at": r[1], "finished_at": r[2], "status": r[3], "records": r[4], "error": r[5]} for r in rows]


# ===== Users (admin CRUD) =====
class UserCreate(BaseModel):
    username: str
    email: Optional[str] = None
    password: str
    role: str = Field("viewer", pattern="^(admin|viewer)$")
    is_active: bool = True

class UserUpdate(BaseModel):
    email: Optional[str] = None
    password: Optional[str] = None
    role: Optional[str] = Field(None, pattern="^(admin|viewer)$")
    is_active: Optional[bool] = None

@app.get('/users', tags=['users'])
def list_users(user=auth_dependency):
    require_role(user, ['admin'])
    with conn() as c:
        cu = c.cursor()
        cu.execute("SELECT id, username, email, role, is_active FROM users ORDER BY id ASC")
        rows = cu.fetchall()
    return [{"id": r[0], "username": r[1], "email": r[2], "role": r[3], "is_active": bool(r[4])} for r in rows]

@app.post('/users', tags=['users'], status_code=201)
def create_user(body: UserCreate, user=auth_dependency):
    require_role(user, ['admin'])
    with conn() as c:
        cu = c.cursor()
        try:
            cu.execute("INSERT INTO users(username, email, password_hash, role, is_active) VALUES (?,?,?,?,?)",
                       (body.username.lower(), body.email, hash_password(body.password), body.role, 1 if body.is_active else 0))
        except Exception:
            cu.execute("INSERT INTO users(username, email, password_hash, role, is_active) VALUES (%s,%s,%s,%s,%s)",
                       (body.username.lower(), body.email, hash_password(body.password), body.role, 1 if body.is_active else 0))
    return {"status":"created","username":body.username.lower()}

@app.patch('/users/{user_id}', tags=['users'])
def update_user(user_id: int, body: UserUpdate, user=auth_dependency):
    require_role(user, ['admin'])
    sets = []
    vals = []
    if body.email is not None:
        sets.append("email=?"); vals.append(body.email)
    if body.password is not None:
        sets.append("password_hash=?"); vals.append(hash_password(body.password))
    if body.role is not None:
        sets.append("role=?"); vals.append(body.role)
    if body.is_active is not None:
        sets.append("is_active=?"); vals.append(1 if body.is_active else 0)
    if not sets:
        return {"status":"noop"}
    sql_set_q = ", ".join(sets)
    with conn() as c:
        cu = c.cursor()
        try:
            cu.execute(f"UPDATE users SET {sql_set_q} WHERE id=?", (*vals, user_id))
        except Exception:
            sql_set_q_pg = ", ".join([s.replace("=?","=%s") for s in sets])
            cu.execute(f"UPDATE users SET {sql_set_q_pg} WHERE id=%s", (*vals, user_id))
    return {"status":"ok"}

@app.delete('/users/{user_id}', tags=['users'])
def delete_user(user_id: int, user=auth_dependency):
    require_role(user, ['admin'])
    with conn() as c:
        cu = c.cursor()
        try:
            cu.execute("DELETE FROM users WHERE id=?", (user_id,))
        except Exception:
            cu.execute("DELETE FROM users WHERE id=%s", (user_id,))
    return {"status":"deleted"}


@app.delete('/jobs/{job_id}', tags=['jobs'])
def delete_job(job_id: int, user=auth_dependency):
    require_role(user, ['admin'])
    with conn() as c:
        cu = c.cursor()
        # delete runs first to avoid FK issues
        try:
            cu.execute("DELETE FROM job_runs WHERE job_id=?", (job_id,))
        except Exception:
            cu.execute("DELETE FROM job_runs WHERE job_id=%s", (job_id,))
        # delete job
        try:
            cu.execute("DELETE FROM jobs WHERE id=?", (job_id,))
        except Exception:
            cu.execute("DELETE FROM jobs WHERE id=%s", (job_id,))
    return {"status":"deleted"}


class JobUpdate(BaseModel):
    description: Optional[str] = None
    recipients: Optional[List[EmailStr]] = None
    is_active: Optional[bool] = None

@app.patch('/jobs/{job_id}', tags=['jobs'])
def update_job(job_id: int, body: JobUpdate, user=auth_dependency):
    require_role(user, ['admin'])
    sets = []
    vals = []
    if body.description is not None:
        sets.append("description=?"); vals.append(body.description)
    if body.recipients is not None:
        sets.append("recipients=?"); vals.append(",".join(body.recipients))
    if body.is_active is not None:
        sets.append("is_active=?"); vals.append(1 if body.is_active else 0)
    if not sets:
        return {"status":"noop"}
    with conn() as c:
        cu = c.cursor()
        try:
            cu.execute(f"UPDATE jobs SET {', '.join(sets)} WHERE id=?", (*vals, job_id))
        except Exception:
            sets_pg = [s.replace("=?","=%s") for s in sets]
            cu.execute(f"UPDATE jobs SET {', '.join(sets_pg)} WHERE id=%s", (*vals, job_id))
    return {"status":"ok"}


from fastapi.responses import StreamingResponse

def _latest_archive(job_id: int, ext: str) -> str | None:
    import glob, os
    os.makedirs('storage/archive', exist_ok=True)
    files = sorted(glob.glob(f'storage/archive/job{job_id}_*.{ext}'))
    return files[-1] if files else None

@app.get('/jobs/{job_id}/export/csv', tags=['jobs'])
def export_job_csv(job_id: int, user=auth_dependency):
    require_role(user, ['admin','viewer'])
    path = _latest_archive(job_id, 'csv')
    if not path:
        raise HTTPException(404, "No archived CSV found; run the job first.")
    data = open(path,'rb').read()
    filename = Path(path).name
    return StreamingResponse(iter([data]), media_type='text/csv', headers={'Content-Disposition': f'attachment; filename="{filename}"'})

@app.get('/jobs/{job_id}/export/pdf', tags=['jobs'])
def export_job_pdf(job_id: int, user=auth_dependency):
    require_role(user, ['admin','viewer'])
    path = _latest_archive(job_id, 'pdf')
    if not path:
        raise HTTPException(404, "No archived PDF found; run the job first.")
    data = open(path,'rb').read()
    filename = Path(path).name
    return StreamingResponse(iter([data]), media_type='application/pdf', headers={'Content-Disposition': f'attachment; filename="{filename}"'})
