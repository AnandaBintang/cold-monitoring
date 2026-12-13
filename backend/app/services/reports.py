"""M7: laporan pengiriman dalam CSV (FR-40, FR-41; keputusan A-16, A-18). Hanya membaca.

Pembaca laporan adalah orang awam, jadi isinya dibuat mudah dibaca: judul kolom berbahasa Indonesia,
waktu dalam zona `REPORT_TIMEZONE` (bawaan WIB) tanpa pecahan detik, keterlambatan dalam jam dan menit,
dan status berupa kata. Penyimpanan dan API tetap UTC; hanya berkas ini yang dikonversi.
"""
import csv
import io
from datetime import datetime
from typing import Callable, Iterator
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app import config
from app.services import history

# Awalan BOM agar Excel membaca berkas sebagai UTF-8 (tanpa ini simbol "°" rusak).
BOM = "﻿"
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_TZ = ZoneInfo(config.REPORT_TIMEZONE)   # zona salah gagal saat start, bukan saat laporan diunduh


def _zone_label() -> str:
    return datetime.now(_TZ).tzname() or config.REPORT_TIMEZONE


def columns() -> list[str]:
    zone = _zone_label()
    return [
        "ID Pengiriman", "ID Perangkat", "Diukur pada (%s)" % zone, "Diterima server pada (%s)" % zone,
        "Keterlambatan", "Suhu (°C)", "Kelembapan (%)", "Status",
        "Garis lintang", "Garis bujur", "Getaran", "Cahaya (lux)",
        "Catatan waktu", "ID kejadian", "Versi model",
    ]


def _text(value: str) -> str:
    """Cegah injeksi rumus di Excel: teks dari perangkat yang diawali =, +, -, @ diberi tanda kutip."""
    return "'" + value if value.startswith(_FORMULA_PREFIXES) else value


def _time(value: datetime | None) -> str:
    """Contoh: 2026-12-13 22:44:07. Urut abjad sama dengan urut waktu, dan dikenali Excel sebagai tanggal."""
    return "" if value is None else value.astimezone(_TZ).strftime("%Y-%m-%d %H:%M:%S")


def _num(value) -> str:
    return "" if value is None else repr(value)


def format_delay(seconds: float) -> str:
    """5410 -> '1 jam 30 menit'. Di bawah semenit -> 'kurang dari 1 menit'."""
    s = max(0, round(seconds))
    if s < 60:
        return "kurang dari 1 menit"
    days, rest = divmod(s, 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    parts = []
    if days:
        parts.append("%d hari" % days)
    if hours:
        parts.append("%d jam" % hours)
    if minutes and not days:
        parts.append("%d menit" % minutes)
    return " ".join(parts)


def _status(label: str | None) -> str:
    return label or "Belum dianalisis"    # tidak pernah dianggap Normal sebelum dianalisis


def _row(shipment_id: str, m: dict) -> list[str]:
    d = m["detection"]
    note = "Jam perangkat lebih cepat dari server" if m["time_flag"] == "AHEAD" else ""
    return [
        shipment_id, _text(m["device_id"]), _time(m["measured_at"]), _time(m["received_at"]),
        format_delay(m["delay_seconds"]), _num(m["temperature"]), _num(m["humidity"]), _status(d["label"]),
        _num(m["latitude"]), _num(m["longitude"]), _num(m["vibration"]), _num(m["light_lux"]),
        note, _text(m["event_id"]), d["model_version"] or "",
    ]


# Jumlah baris per potongan. Satu potongan = satu kali baca database dan satu string yang dikirim.
# Mengirim per baris terbukti jauh lebih lambat (tiap potongan menyeberang ke thread pool).
CHUNK_SIZE = 2000


def shipment_csv(session_factory: Callable[[], Session], shipment_id: str) -> Iterator[str]:
    """Hasilkan CSV per potongan baris, urut waktu ukur. Potongan pertama memuat BOM dan judul kolom.

    Menerima pabrik sesi, bukan sesi: respons mengalir setelah handler selesai dan sesi permintaan
    sudah ditutup, jadi aliran memakai sesi sendiri. Pengiriman yang tidak ada melempar
    `ShipmentNotFound` saat potongan pertama diminta, sebelum respons dimulai.
    """
    with session_factory() as session:
        sid = history.require_shipment(session, shipment_id).shipment_id
        session.rollback()          # jangan menahan koneksi selama pembaca menerima potongan pertama
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\r\n")

        def flush() -> str:
            text = buf.getvalue()
            buf.seek(0)
            buf.truncate()
            return text

        writer.writerow(columns())
        yield BOM + flush()
        for items in history.iter_measurement_chunks(session, sid, CHUNK_SIZE):
            writer.writerows(_row(sid, m) for m in items)
            yield flush()
