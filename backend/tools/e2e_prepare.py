"""Siapkan database kosong untuk tes end to end frontend (Playwright).

Membuat ulang database, menjalankan migrasi, dan membuat satu Administrator. Menolak berjalan
bila nama database tidak berakhiran `_e2e`, supaya tidak pernah menghapus database lain
(termasuk milik Anda di port bawaan).

Pemakaian (dari `backend/`): DATABASE_URL=... ADMIN_PASSWORD=... python -m tools.e2e_prepare
"""
import os
import subprocess
import sys

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


def main() -> None:
    url = make_url(os.environ["DATABASE_URL"])
    name = url.database or ""
    if not name.endswith("_e2e"):
        sys.exit("Nama database harus berakhiran _e2e (diterima: %r). Tidak ada yang diubah." % name)
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text('DROP DATABASE IF EXISTS "%s" WITH (FORCE)' % name))
        c.execute(text('CREATE DATABASE "%s"' % name))
    admin.dispose()
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    subprocess.run([sys.executable, "-m", "tools.create_admin", "--username", "admin"], check=True)
    print("Database %s siap." % name)


if __name__ == "__main__":
    main()
