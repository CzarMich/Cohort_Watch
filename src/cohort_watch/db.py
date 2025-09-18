import os
import psycopg2
from contextlib import contextmanager

def dsn() -> str:
    host = os.getenv("DB_HOST", "db")
    port = os.getenv("DB_PORT", "5432")
    name = os.getenv("DB_NAME", "cohort_watch")
    user = os.getenv("DB_USER", "admin")
    pwd  = os.getenv("DB_PASSWORD", "admin")
    return f"host={host} port={port} dbname={name} user={user} password={pwd}"

@contextmanager
def conn():
    c = psycopg2.connect(dsn())
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()
