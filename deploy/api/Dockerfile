FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1     PYTHONDONTWRITEBYTECODE=1     PYTHONPATH=/app/src

WORKDIR /app

# System deps for psycopg2
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libpq-dev && rm -rf /var/lib/apt/lists/*

COPY src /app/src

# Minimal requirements
RUN pip install --no-cache-dir fastapi==0.111.0 uvicorn[standard]==0.30.0 psycopg2==2.9.9 pydantic==2.7.4     PyJWT==2.8.0 bcrypt==4.1.3 apscheduler==3.10.4 reportlab==4.2.2 python-multipart==0.0.9

EXPOSE 8000
CMD ["uvicorn","cohort_watch.api:app","--host","0.0.0.0","--port","8000"]
