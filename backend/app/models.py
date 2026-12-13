"""Model database sesuai SDD bagian 5 (sembilan tabel).

Semua kolom waktu berupa TIMESTAMPTZ dan disimpan sebagai waktu absolut (UTC).
"""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer,
    Numeric, String, Text, UniqueConstraint, func, text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


TS = DateTime(timezone=True)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('ADMINISTRATOR','OPERATOR','MANAJER')", name="ck_users_role"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    full_name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(15))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())


class UserSession(Base):
    """Sesi login. Token asli tidak disimpan, hanya hash SHA-256-nya (A-10)."""
    __tablename__ = "user_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(TS)


class Shipment(Base):
    __tablename__ = "shipments"
    __table_args__ = (
        CheckConstraint("status IN ('AKTIF','SELESAI')", name="ck_shipments_status"),
        CheckConstraint(
            "temp_min_c IS NULL OR temp_max_c IS NULL OR temp_min_c <= temp_max_c",
            name="ck_shipments_temp_range",
        ),
    )
    shipment_id: Mapped[str] = mapped_column(String(30), primary_key=True)
    commodity_type: Mapped[str] = mapped_column(String(60))
    temp_min_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    temp_max_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    origin: Mapped[str | None] = mapped_column(String(100))
    destination: Mapped[str | None] = mapped_column(String(100))
    driver_name: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(10), server_default="AKTIF")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    closed_at: Mapped[datetime | None] = mapped_column(TS)


class Device(Base):
    __tablename__ = "devices"
    device_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    description: Mapped[str | None] = mapped_column(String(150))
    credential_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    registered_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())


class ShipmentDevice(Base):
    __tablename__ = "shipment_devices"
    __table_args__ = (
        # Satu perangkat hanya boleh terpasang aktif pada satu pengiriman.
        Index(
            "uq_shipment_devices_active_device", "device_id",
            unique=True, postgresql_where=text("detached_at IS NULL"),
        ),
    )
    shipment_id: Mapped[str] = mapped_column(
        ForeignKey("shipments.shipment_id", ondelete="RESTRICT"), primary_key=True)
    device_id: Mapped[str] = mapped_column(
        ForeignKey("devices.device_id", ondelete="RESTRICT"), primary_key=True)
    attached_at: Mapped[datetime] = mapped_column(TS)
    detached_at: Mapped[datetime | None] = mapped_column(TS)


class SyncLog(Base):
    __tablename__ = "sync_logs"
    __table_args__ = (
        CheckConstraint(
            "items_total = items_accepted + items_duplicate + items_rejected",
            name="ck_sync_logs_total",
        ),
        Index("ix_sync_logs_device_received", "device_id", "received_at"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.device_id", ondelete="RESTRICT"))
    received_at: Mapped[datetime] = mapped_column(TS)
    items_total: Mapped[int] = mapped_column(Integer)
    items_accepted: Mapped[int] = mapped_column(Integer)
    items_duplicate: Mapped[int] = mapped_column(Integer)
    items_rejected: Mapped[int] = mapped_column(Integer)


class Measurement(Base):
    __tablename__ = "measurements"
    __table_args__ = (
        UniqueConstraint("device_id", "event_id", name="uq_measurements_device_event"),
        CheckConstraint("humidity_pct IS NULL OR humidity_pct BETWEEN 0 AND 100", name="ck_meas_humidity"),
        CheckConstraint("latitude IS NULL OR latitude BETWEEN -90 AND 90", name="ck_meas_latitude"),
        CheckConstraint("longitude IS NULL OR longitude BETWEEN -180 AND 180", name="ck_meas_longitude"),
        CheckConstraint("time_flag IN ('NORMAL','AHEAD')", name="ck_meas_time_flag"),
        Index("ix_measurements_shipment_measured", "shipment_id", "measured_at"),
        Index("ix_measurements_device_measured", "device_id", "measured_at"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64))
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.device_id", ondelete="RESTRICT"))
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.shipment_id", ondelete="RESTRICT"))
    sync_log_id: Mapped[int] = mapped_column(ForeignKey("sync_logs.id", ondelete="RESTRICT"))
    measured_at: Mapped[datetime] = mapped_column(TS)
    received_at: Mapped[datetime] = mapped_column(TS)
    temperature_c: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    humidity_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    vibration: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    light_lux: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    time_flag: Mapped[str] = mapped_column(String(10), server_default="NORMAL")


class DetectionResult(Base):
    __tablename__ = "detection_results"
    __table_args__ = (
        UniqueConstraint("measurement_id", "model_version", name="uq_detection_measurement_model"),
        CheckConstraint("label IN ('NORMAL','ANOMALI')", name="ck_detection_label"),
        Index("ix_detection_results_anomali", "measurement_id", postgresql_where=text("label = 'ANOMALI'")),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    measurement_id: Mapped[int] = mapped_column(ForeignKey("measurements.id", ondelete="RESTRICT"))
    label: Mapped[str] = mapped_column(String(10))
    model_version: Mapped[str] = mapped_column(String(30))
    analyzed_at: Mapped[datetime] = mapped_column(TS)


class AnalysisJob(Base):
    __tablename__ = "analysis_jobs"
    __table_args__ = (
        CheckConstraint("status IN ('PENDING','RUNNING','DONE','FAILED')", name="ck_jobs_status"),
        Index("ix_analysis_jobs_status_created", "status", "created_at"),
        # Satu job PENDING per pasangan perangkat dan pengiriman: data terlambat digabung
        # ke job yang sama dengan mengambil from_measured_at paling awal.
        Index(
            "uq_analysis_jobs_pending", "device_id", "shipment_id",
            unique=True, postgresql_where=text("status = 'PENDING'"),
        ),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.device_id", ondelete="RESTRICT"))
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.shipment_id", ondelete="RESTRICT"))
    from_measured_at: Mapped[datetime] = mapped_column(TS)
    status: Mapped[str] = mapped_column(String(10), server_default="PENDING")
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(TS)
    finished_at: Mapped[datetime | None] = mapped_column(TS)
    error_message: Mapped[str | None] = mapped_column(String(500))


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint("actor_type IN ('USER','DEVICE','SYSTEM')", name="ck_audit_actor"),
        Index("ix_audit_logs_created", "created_at"),
        Index("ix_audit_logs_entity", "entity", "entity_id"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    actor_type: Mapped[str] = mapped_column(String(10))
    action: Mapped[str] = mapped_column(String(40))
    entity: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    detail: Mapped[str | None] = mapped_column(Text)
