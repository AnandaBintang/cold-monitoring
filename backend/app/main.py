from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.api import audit, auth, dashboard, devices, ice_calculations, measurements, shipments, users


def create_app(cors_origins: list[str] | None = None) -> FastAPI:
    app = FastAPI(
        title="Smart Cold Chain Monitoring", version="0.1.0",
        description="API backend pemantauan rantai dingin. Ringkasan kontrak dan aturan: docs/API.md.")
    origins = config.CORS_ORIGINS if cors_origins is None else cors_origins
    if origins:
        # Autentikasi memakai header Authorization, bukan cookie, jadi kredensial lintas
        # origin tidak diaktifkan dan hanya metode dan header yang dipakai API yang diizinkan.
        app.add_middleware(
            CORSMiddleware, allow_origins=origins, allow_credentials=False,
            allow_methods=["GET", "POST", "PUT"], allow_headers=["Authorization", "Content-Type"])
    routers = (
        (measurements, "Measurements (device)"), (auth, "Auth"), (users, "Users"),
        (devices, "Devices"), (shipments, "Shipments"), (dashboard, "Dashboard"),
        (ice_calculations, "Ice calculator"), (audit, "Audit"))
    for module, tag in routers:
        app.include_router(module.router, prefix="/api/v1", tags=[tag])
    return app


app = create_app()
