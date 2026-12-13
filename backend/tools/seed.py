"""Buat data awal untuk pengembangan: admin, satu pengiriman, satu perangkat terpasang.

Pemakaian: python -m tools.seed --device IOT-001 --shipment SHP-2026-001
Kredensial perangkat hanya ditampilkan sekali.
"""
import argparse
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Device, Shipment, ShipmentDevice, User
from app.security import hash_credential, hash_password, new_device_credential


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="IOT-001")
    ap.add_argument("--shipment", default="SHP-2026-001")
    ap.add_argument("--commodity", default="Tuna")
    ap.add_argument("--admin-password", default="ganti-saya")
    args = ap.parse_args()

    with SessionLocal() as s:
        if s.get(Device, args.device):
            raise SystemExit("Perangkat %s sudah ada. Pakai --device lain." % args.device)
        admin = s.scalar(select(User).where(User.username == "admin"))
        if admin is None:
            admin = User(username="admin", full_name="Administrator", role="ADMINISTRATOR",
                         password_hash=hash_password(args.admin_password))
            s.add(admin)
            s.flush()
        if s.get(Shipment, args.shipment) is None:
            s.add(Shipment(shipment_id=args.shipment, commodity_type=args.commodity, created_by=admin.id))
        credential = new_device_credential()
        s.add(Device(device_id=args.device, credential_hash=hash_credential(credential)))
        s.flush()
        s.add(ShipmentDevice(shipment_id=args.shipment, device_id=args.device,
                             attached_at=datetime.now(timezone.utc) - timedelta(days=2)))
        s.commit()
    print("device_id : %s\nshipment  : %s\nkredensial: %s" % (args.device, args.shipment, credential))


if __name__ == "__main__":
    main()
