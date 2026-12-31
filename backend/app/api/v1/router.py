"""All v1 routes, mounted under /api/v1 in app.main."""

from fastapi import APIRouter

from app.api.v1 import destinations, generation, health, jobs, places, trips

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(trips.router)
api_router.include_router(places.router)
api_router.include_router(destinations.router)
api_router.include_router(generation.router)
api_router.include_router(jobs.router)
