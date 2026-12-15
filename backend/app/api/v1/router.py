"""All v1 routes, mounted under /api/v1 in app.main."""

from fastapi import APIRouter

from app.api.v1 import health, places, trips

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(trips.router)
api_router.include_router(places.router)
