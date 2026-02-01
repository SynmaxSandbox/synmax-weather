"""
API v1 router - all endpoints.
"""

from fastapi import APIRouter

from . import data, regions, metrics, models

api_router = APIRouter()

# Data endpoints
api_router.include_router(data.router, prefix="/data", tags=["data"])
api_router.include_router(regions.router, prefix="/regions", tags=["regions"])

# Metrics endpoints
api_router.include_router(metrics.router, prefix="/metrics", tags=["metrics"])

# Models endpoints
api_router.include_router(models.router, prefix="/models", tags=["models"])
