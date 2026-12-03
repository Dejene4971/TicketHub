#!/bin/sh
set -e

echo "Waiting for PostgreSQL..."
python - <<'EOF'
import os
import sys
import time
import psycopg

db_url = os.environ.get("DATABASE_URL")
host = os.environ.get("POSTGRES_HOST", "db")
port = os.environ.get("POSTGRES_PORT", "5432")
dbname = os.environ.get("POSTGRES_DB", "tickethub")
user = os.environ.get("POSTGRES_USER", "tickethub")
password = os.environ.get("POSTGRES_PASSWORD", "")

for attempt in range(30):
    try:
        if db_url:
            conn = psycopg.connect(db_url, connect_timeout=3)
        else:
            conn = psycopg.connect(
                host=host,
                port=port,
                dbname=dbname,
                user=user,
                password=password,
                connect_timeout=3,
            )
        conn.close()
        print("PostgreSQL is ready.")
        sys.exit(0)
    except Exception as exc:
        print(f"Waiting for DB (attempt {attempt + 1}/30): {exc}")
        time.sleep(1)

print("PostgreSQL did not become ready in time.", file=sys.stderr)
sys.exit(1)
EOF

echo "Applying database migrations..."
python manage.py migrate --noinput

echo "Collecting static files..."
python manage.py collectstatic --noinput

exec "$@"
