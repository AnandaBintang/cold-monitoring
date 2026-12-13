from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.api import auth, dashboard, devices, ice_calculations, measurements, shipments, users


def create_app(cors_origins: list[str] | None = None) -> FastAPI:
    app = FastAPI(title="Smart Cold Chain Monitoring")
    origins = config.CORS_ORIGINS if cors_origins is None else cors_origins
    if origins:
        # Autentikasi memakai header Authorization, bukan cookie, jadi kredensial lintas
        # origin tidak diaktifkan dan hanya metode dan header yang dipakai API yang diizinkan.
        app.add_middleware(
            CORSMiddleware, allow_origins=origins, allow_credentials=False,
            allow_methods=["GET", "POST", "PUT"], allow_headers=["Authorization", "Content-Type"])
    for module in (measurements, auth, users, devices, shipments, dashboard, ice_calculations):
        app.include_router(module.router, prefix="/api/v1")
    return app


app = create_app()
