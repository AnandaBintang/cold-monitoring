from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.db import SessionLocal, get_session
from app.models import Shipment, User
from app.schemas.audit import SyncLogOut
from app.schemas.history import MeasurementPage, Traceability
from app.schemas.shipments import (
    AttachDevice, AttachmentOut, ShipmentCreate, ShipmentDetail, ShipmentOut, ShipmentUpdate)
from app.services import audit_view, history, reports, shipments

router = APIRouter(prefix="/shipments")
Writer = Annotated[User, Depends(require_role("ADMINISTRATOR", "OPERATOR"))]
Reader = Annotated[User, Depends(get_current_user)]
Db = Annotated[Session, Depends(get_session)]


def _out(s: Shipment, user: User) -> dict:
    return {
        "shipment_id": s.shipment_id, "commodity_type": s.commodity_type,
        "temp_min_c": s.temp_min_c, "temp_max_c": s.temp_max_c,
        "origin": s.origin, "destination": s.destination,
        # A-22: nama pengemudi disembunyikan bagi MANAJER.
        "driver_name": None if user.role == "MANAJER" else s.driver_name,
        "status": s.status, "created_at": s.created_at, "closed_at": s.closed_at,
    }


def _map(exc: Exception):
    if isinstance(exc, shipments.ShipmentNotFound):
        return HTTPException(404, "Pengiriman tidak ditemukan.")
    if isinstance(exc, shipments.ShipmentClosed):
        return HTTPException(409, "Pengiriman sudah selesai dan tidak dapat diubah.")
    if isinstance(exc, shipments.InvalidTempRange):
        return HTTPException(422, "Suhu minimum tidak boleh lebih besar dari suhu maksimum.")
    return exc


@router.get("", response_model=list[ShipmentOut])
def list_shipments(user: Reader, session: Db, status: Literal["AKTIF", "SELESAI"] | None = None):
    return [_out(s, user) for s in shipments.list_shipments(session, status)]


@router.post("", response_model=ShipmentOut, status_code=201)
def create_shipment(payload: ShipmentCreate, user: Writer, session: Db):
    try:
        return _out(shipments.create_shipment(session, user, **payload.model_dump()), user)
    except shipments.InvalidTempRange as e:
        raise _map(e)


@router.get("/{shipment_id}", response_model=ShipmentDetail)
def get_shipment(shipment_id: str, user: Reader, session: Db):
    try:
        s = history.require_shipment(session, shipment_id)
    except shipments.ShipmentNotFound as e:
        raise _detail_errors(e)
    return {**_out(s, user), "devices": history.attachments(session, shipment_id)}


@router.put("/{shipment_id}", response_model=ShipmentOut)
def update_shipment(shipment_id: str, payload: ShipmentUpdate, user: Writer, session: Db):
    try:
        s = shipments.update_shipment(session, user, shipment_id,
                                      **payload.model_dump(exclude_unset=True))
    except (shipments.ShipmentNotFound, shipments.ShipmentClosed, shipments.InvalidTempRange) as e:
        raise _map(e)
    return _out(s, user)


@router.post("/{shipment_id}/close", response_model=ShipmentOut)
def close_shipment(shipment_id: str, user: Writer, session: Db):
    try:
        s = shipments.close_shipment(session, user, shipment_id)
    except (shipments.ShipmentNotFound, shipments.ShipmentClosed) as e:
        raise _map(e)
    return _out(s, user)


@router.post("/{shipment_id}/devices", response_model=AttachmentOut, status_code=201)
def attach_device(shipment_id: str, payload: AttachDevice, user: Writer, session: Db):
    try:
        link = shipments.attach_device(session, user, shipment_id, payload.device_id,
                                       payload.attached_at)
    except (shipments.ShipmentNotFound, shipments.ShipmentClosed) as e:
        raise _map(e)
    except shipments.DeviceInvalid:
        raise HTTPException(422, "Perangkat tidak terdaftar atau tidak aktif.")
    except shipments.InvalidAttachTime:
        raise HTTPException(422, "Waktu pemasangan tidak boleh di masa depan.")
    except shipments.DeviceBusy:
        raise HTTPException(409, "Perangkat masih terpasang di pengiriman aktif atau sudah pernah terpasang di pengiriman ini.")
    return {"shipment_id": link.shipment_id, "device_id": link.device_id,
            "attached_at": link.attached_at, "detached_at": link.detached_at}


def _detail_errors(exc: Exception):
    if isinstance(exc, shipments.ShipmentNotFound):
        return HTTPException(404, "Pengiriman tidak ditemukan.")
    return HTTPException(422, "Cursor tidak valid.")


@router.get("/{shipment_id}/measurements", response_model=MeasurementPage)
def list_measurements(
    shipment_id: str, user: Reader, session: Db,
    start: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    end: Annotated[AwareDatetime | None, Query(alias="to")] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    cursor: str | None = None,
):
    try:
        items, nxt = history.list_measurements(
            session, shipment_id, start=start, end=end, limit=limit, cursor=cursor)
    except (shipments.ShipmentNotFound, history.InvalidCursor) as e:
        raise _detail_errors(e)
    return {"items": items, "next_cursor": nxt}


@router.get("/{shipment_id}/anomalies", response_model=MeasurementPage)
def list_anomalies(
    shipment_id: str, user: Reader, session: Db,
    start: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    end: Annotated[AwareDatetime | None, Query(alias="to")] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    cursor: str | None = None,
):
    try:
        items, nxt = history.list_measurements(
            session, shipment_id, start=start, end=end, limit=limit, cursor=cursor,
            anomalies_only=True)
    except (shipments.ShipmentNotFound, history.InvalidCursor) as e:
        raise _detail_errors(e)
    return {"items": items, "next_cursor": nxt}


@router.get("/{shipment_id}/syncs", response_model=list[SyncLogOut])
def list_syncs(shipment_id: str, user: Reader, session: Db,
               limit: Annotated[int, Query(ge=1, le=200)] = 50):
    """Riwayat kiriman data dari perangkat yang terpasang pada pengiriman ini (terbaru dulu)."""
    try:
        history.require_shipment(session, shipment_id)
    except shipments.ShipmentNotFound as e:
        raise _detail_errors(e)
    return [{"received_at": s.received_at, "device_id": s.device_id, "items_total": s.items_total,
             "items_accepted": s.items_accepted, "items_duplicate": s.items_duplicate,
             "items_rejected": s.items_rejected} for s in audit_view.shipment_syncs(session, shipment_id, limit)]


@router.get("/{shipment_id}/traceability", response_model=Traceability)
def get_traceability(shipment_id: str, user: Reader, session: Db):
    try:
        data = history.traceability(session, shipment_id)
    except shipments.ShipmentNotFound as e:
        raise _detail_errors(e)
    data["shipment"] = _out(data["shipment"], user)   # A-22: nama pengemudi per peran
    return data


@router.get("/{shipment_id}/report")
def download_report(shipment_id: str, user: Reader, format: Literal["csv"] = "csv"):
    try:
        rows = reports.shipment_csv(SessionLocal, shipment_id)
        first = next(rows)          # memicu 404 sebelum respons mulai dikirim
    except shipments.ShipmentNotFound as e:
        raise _detail_errors(e)

    def stream():
        yield first
        yield from rows

    return StreamingResponse(stream(), media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": 'attachment; filename="%s.csv"' % shipment_id})
