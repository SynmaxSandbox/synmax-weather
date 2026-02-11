"""
Data endpoints - weather data retrieval and URMA queries.
"""

from typing import Optional, List
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from loguru import logger

from app.core import get_db, cache
from app.models.data import RegionalWeatherStats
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


@router.get("/observation/current/{region_id}")
async def get_current_conditions(region_id: str):
    """Get current weather conditions for a region.

    This is a stub endpoint - returns None to indicate no current data available.
    Real implementation would query live weather data sources.
    """
    # Return empty/null response to indicate no current data
    # The frontend handles this gracefully by showing "No data"
    return None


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
        # Cache key includes version to invalidate old cached data with serialization issues
        # v4: Fixed regionmask index issue (was checking mask==1, now using ~isnan)
        cache_key = f"urma:v4:{request.region_id}:{request.start_date}:{request.end_date}:{','.join(request.variables)}"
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

        import math

        def safe_float(val):
            """Convert to float, replacing NaN/Inf with None."""
            if val is None:
                return None
            try:
                f = float(val)
                if math.isnan(f) or math.isinf(f):
                    return None
                return f
            except (TypeError, ValueError):
                return None

        # Convert to response - ensure timestamps are ISO format strings and handle NaN/Inf
        data_points = [
            {
                "timestamp": row["timestamp"].isoformat() if hasattr(row["timestamp"], 'isoformat') else str(row["timestamp"]),
                "variable": row["variable"],
                "mean": safe_float(row["mean"]),
                "median": safe_float(row["median"]),
                "variance": safe_float(row["variance"]),
                "units": str(row["units"]) if row["units"] else "",
                "coverage_percentage": safe_float(row["coverage_percentage"]) or 0.0,
            }
            for _, row in df.iterrows()
        ]

        # Filter out data points where all numeric values are None
        data_points = [dp for dp in data_points if dp["mean"] is not None or dp["median"] is not None]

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


@router.get("/regional-stats")
async def get_regional_stats(
    region_id: str = Query(..., description="Region ID (e.g., metro_1)"),
    variables: str = Query("temperature", description="Comma-separated variables"),
    start_date: str = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(None, description="End date (YYYY-MM-DD)"),
    data_source: str = Query("urma", description="Data source (urma, hrrr, etc.)"),
    aggregation: str = Query("hourly", description="Aggregation level (hourly, daily)"),
    db: AsyncSession = Depends(get_db),
):
    """
    Get regional weather statistics from the database (fast!).

    This endpoint queries pre-aggregated data from PostgreSQL instead of
    fetching from URMA on-demand. Data must be ingested first using the
    ingestion service.
    """
    try:
        # Parse variables
        variable_list = [v.strip() for v in variables.split(",")]

        # Default date range: last 7 days
        if not end_date:
            end_dt = datetime.utcnow()
        else:
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")

        if not start_date:
            start_dt = end_dt - timedelta(days=7)
        else:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")

        # Map frontend variable names to DB variable names
        variable_map = {
            "temperature": "t2m",
            "humidity": "r2",
            "wind_speed": "u10",
            "u_wind": "u10",
            "v_wind": "v10",
            "pressure": "msl",
            "precipitation": "tp",
            "cloud_cover": "tcc",
        }

        db_variables = []
        for v in variable_list:
            mapped = variable_map.get(v, v)
            if mapped not in db_variables:
                db_variables.append(mapped)

        # Query database
        query = select(RegionalWeatherStats).where(
            and_(
                RegionalWeatherStats.region_id == region_id,
                RegionalWeatherStats.data_source == data_source,
                RegionalWeatherStats.variable.in_(db_variables),
                RegionalWeatherStats.timestamp >= start_dt,
                RegionalWeatherStats.timestamp <= end_dt,
                RegionalWeatherStats.aggregation == aggregation,
            )
        ).order_by(RegionalWeatherStats.timestamp)

        result = await db.execute(query)
        rows = result.scalars().all()

        if not rows:
            return {
                "query_info": {
                    "region_id": region_id,
                    "variables": variable_list,
                    "start_date": start_dt.isoformat(),
                    "end_date": end_dt.isoformat(),
                    "data_source": data_source,
                },
                "data": [],
                "summary": {
                    "total_timestamps": 0,
                    "total_data_points": 0,
                    "message": "No data found. Run ingestion first.",
                },
            }

        # Convert to response format
        data_points = [
            {
                "timestamp": row.timestamp.isoformat(),
                "variable": row.variable,
                "mean": row.mean,
                "median": row.median,
                "min_value": row.min_value,
                "max_value": row.max_value,
                "variance": row.variance,
                "std_dev": row.std_dev,
                "units": row.units or "",
                "coverage_percentage": row.coverage_percentage or 0.0,
            }
            for row in rows
        ]

        # Get unique timestamps and variables
        timestamps = set(row.timestamp for row in rows)
        variables_found = set(row.variable for row in rows)

        return {
            "query_info": {
                "region_id": region_id,
                "variables": variable_list,
                "start_date": start_dt.isoformat(),
                "end_date": end_dt.isoformat(),
                "data_source": data_source,
                "aggregation": aggregation,
            },
            "data": data_points,
            "summary": {
                "total_timestamps": len(timestamps),
                "total_data_points": len(data_points),
                "variables": list(variables_found),
            },
        }

    except Exception as e:
        logger.error(f"Regional stats query error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
