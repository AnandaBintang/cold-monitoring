#!/bin/sh
# Menyiapkan database e2e lalu menjalankan API. Dipanggil oleh playwright.config.ts.
# Memakai Python dari backend/.venv. Database harus berakhiran _e2e dan server PostgreSQL harus sudah berjalan.
set -e
cd "$(dirname "$0")/../../backend"
: "${E2E_DATABASE_URL:=postgresql+psycopg://coldchain:coldchain@127.0.0.1:5433/coldchain_e2e}"
: "${E2E_ADMIN_PASSWORD:=e2e-admin-pass-1}"
export DATABASE_URL="$E2E_DATABASE_URL" ADMIN_PASSWORD="$E2E_ADMIN_PASSWORD"
export MODEL_PATH="${MODEL_PATH:-ml/models/dt-demo.joblib}"
PY=.venv/bin/python
[ -f "$MODEL_PATH" ] || { echo "Model $MODEL_PATH tidak ada. Buat model demo dulu (docs/DEMO.md, bagian Persiapan)." >&2; exit 1; }
$PY -m tools.e2e_prepare
exec $PY -m uvicorn app.main:app --host 127.0.0.1 --port 8765
