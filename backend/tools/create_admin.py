"""Buat akun Administrator pertama di database baru (tanpa data demo).

Pemakaian: python -m tools.create_admin --username admin --full-name "Nama Lengkap"
Kata sandi diminta lewat prompt (tidak tampil, tidak masuk riwayat shell). Untuk otomasi, set
environment ADMIN_PASSWORD. Berbeda dari `tools.seed`, perintah ini tidak membuat perangkat atau
pengiriman, dan menolak kata sandi pendek.
"""
import argparse
import getpass
import os

from sqlalchemy import select

from app.db import SessionLocal
from app.models import User
from app.security import hash_password
from app.services import audit

MIN_PASSWORD = 8


def create_admin(username: str, full_name: str, password: str) -> None:
    if len(password) < MIN_PASSWORD:
        raise SystemExit("Kata sandi minimal %d karakter." % MIN_PASSWORD)
    with SessionLocal() as s:
        if s.scalar(select(User).where(User.username == username)) is not None:
            raise SystemExit("Username %s sudah ada." % username)
        user = User(username=username, full_name=full_name, role="ADMINISTRATOR",
                    password_hash=hash_password(password))
        s.add(user)
        s.flush()
        audit.record(s, "SYSTEM", "admin_bootstrapped", "user", str(user.id), {"username": username})
        s.commit()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--username", default="admin")
    ap.add_argument("--full-name", default="Administrator")
    args = ap.parse_args()
    password = os.environ.get("ADMIN_PASSWORD")
    if not password:
        password = getpass.getpass("Kata sandi: ")
        if password != getpass.getpass("Ulangi kata sandi: "):
            raise SystemExit("Kata sandi tidak sama.")
    create_admin(args.username, args.full_name, password)
    print("Administrator %s dibuat." % args.username)


if __name__ == "__main__":
    main()
