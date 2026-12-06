from fastapi import FastAPI

from app.api import auth, dashboard, devices, ice_calculations, measurements, shipments, users

app = FastAPI(title="Smart Cold Chain Monitoring")
app.include_router(measurements.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(devices.router, prefix="/api/v1")
app.include_router(shipments.router, prefix="/api/v1")
app.include_router(dashboard.router, prefix="/api/v1")
app.include_router(ice_calculations.router, prefix="/api/v1")
