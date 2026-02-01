"""
Data endpoints - weather data retrieval and URMA queries.
"""

from typing import Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.core import get_db, cache
from app.schemas.data import (
    ForecastRequest,
    WeatherDataResponse,
    URMARegionalQueryRequest,
    URMARegionalStatsResponse,
    URMARegionalStatsPoint,
)

router = APIRouter()


@router.get("/forecast/{model}/{variable}")
async def get_forecast_data(
    model: str,
    variable: str,
    region_id: Optional[str] = Query(None),
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    db: AsyncSession = Depends(get_db),
):
    """Get forecast data for a specific model and variable."""
    cache_key = f"forecast:{model}:{variable}:{region_id}"
    cached = await cache.get(cache_key)
    if cached:
        return cached

    # TODO: Implement actual data retrieval
    response = {
        "model": model,
        "variable": variable,
        "region_id": region_id,
        "start_time": start_time or datetime.now(),
        "end_time": end_time or datetime.now() + timedelta(hours=24),
        "data": [],
        "metadata": {"source": "placeholder"},
    }

    await cache.set(cache_key, response, ttl=3600)
    return response


@router.get("/observation/{variable}")
async def get_observation_data(
    variable: str,
    region_id: Optional[str] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
):
    """Get observation data for a specific variable."""
    return {
        "model": "observation",
        "variable": variable,
        "region_id": region_id,
        "data": [],
        "metadata": {"source": "placeholder"},
    }


@router.get("/historical/{variable}")
async def get_historical_data(
    variable: str,
    start_time: datetime,
    end_time: datetime,
    region_id: Optional[str] = None,
):
    """Get historical data for a specific variable."""
    return {
        "model": "historical",
        "variable": variable,
        "region_id": region_id,
        "start_time": start_time,
        "end_time": end_time,
        "data": [],
    }


@router.post("/urma/regional-stats")
async def query_urma_regional_stats(request: URMARegionalQueryRequest):
    """
    Query URMA regional statistics for a region over a date range.

    This is the main endpoint for getting weather data aggregated by region.
    """
    try:
        cache_key = f"urma:{request.region_id}:{request.start_date}:{request.end_date}"
        cached = await cache.get(cache_key)
        if cached:
            logger.info(f"Cache hit for URMA query: {request.region_id}")
            return cached

        from app.services.urma_query_engine import get_urma_query_engine

        engine = get_urma_query_engine()

        # Validate region
        region_info = engine.get_region_info(request.region_id)
        if not region_info:
            available = [r["id"] for r in engine.get_available_regions()]
            raise HTTPException(
                status_code=404,
                detail=f"Region {request.region_id} not found. Available: {available}",
            )

        # Query URMA data
        logger.info(f"Querying URMA: {request.region_id} from {request.start_date} to {request.end_date}")
        df = engine.query_urma_timeseries(
            start_date=request.start_date,
            end_date=request.end_date,
            region_id=request.region_id,
            variables=request.variables,
            freq=request.frequency,
        )

        if df.empty:
            return {
                "query_info": request.dict(),
                "region_info": region_info,
                "data": [],
                "summary": {"total_timestamps": 0},
            }

        # Convert to response
        data_points = [
            {
                "timestamp": row["timestamp"],
                "variable": row["variable"],
                "mean": row["mean"],
                "median": row["median"],
                "variance": row["variance"],
                "units": row["units"],
                "coverage_percentage": row["coverage_percentage"],
            }
            for _, row in df.iterrows()
        ]

        response = {
            "query_info": {
                "start_date": str(request.start_date),
                "end_date": str(request.end_date),
                "region_id": request.region_id,
                "variables": request.variables,
            },
            "region_info": region_info,
            "data": data_points,
            "summary": {
                "total_timestamps": len(df["timestamp"].unique()),
                "total_data_points": len(df),
                "variables": df["variable"].unique().tolist(),
            },
        }

        await cache.set(cache_key, response, ttl=21600)  # 6 hours
        return response

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"URMA query error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
