import os, sqlite3
from contextlib import contextmanager
from urllib.parse import urlparse
import psycopg2

DB_URL = os.getenv("DB_URL", "sqlite:///cohort_watch.db")  # sqlite default

def _is_postgres(url: str) -> bool:
    return url.startswith("postgres://") or url.startswith("postgresql://") or url.startswith("postgis://")

@contextmanager
def conn():
    if _is_postgres(DB_URL):
        con = psycopg2.connect(DB_URL)
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
    else:
        path = DB_URL.split("///",1)[1] if "///" in DB_URL else "cohort_watch.db"
        con = sqlite3.connect(path)
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
