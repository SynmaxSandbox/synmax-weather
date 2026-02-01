"""
Regions endpoints - geographic region management.
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from loguru import logger

from app.services.regions import get_region_manager

router = APIRouter()


@router.get("/")
async def get_regions(
    region_type: Optional[str] = Query(None, description="Filter by type"),
    country: Optional[str] = Query(None, description="Filter by country code"),
):
    """Get list of available geographic regions."""
    try:
        manager = get_region_manager()

        if region_type and country:
            regions = manager.get_regions_by_type(region_type)
            regions = [r for r in regions if r["country"].upper() == country.upper()]
        elif region_type:
            regions = manager.get_regions_by_type(region_type)
        elif country:
            regions = manager.get_regions_by_country(country)
        else:
            regions = manager.get_all_regions()

        return {
            "regions": regions,
            "total": len(regions),
            "filters": {"region_type": region_type, "country": country},
        }

    except Exception as e:
        logger.error(f"Error retrieving regions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/statistics")
async def get_region_statistics():
    """Get statistics about available regions."""
    try:
        manager = get_region_manager()
        return manager.get_region_statistics()
    except Exception as e:
        logger.error(f"Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{region_id}")
async def get_region(region_id: str):
    """Get specific region by ID."""
    try:
        manager = get_region_manager()
        region = manager.get_region(region_id)

        if not region:
            raise HTTPException(status_code=404, detail=f"Region {region_id} not found")

        return region

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving region {region_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{region_id}/bounds")
async def get_region_bounds(region_id: str):
    """Get the bounding box of a region."""
    try:
        manager = get_region_manager()
        bounds = manager.get_region_bounds(region_id)

        if not bounds:
            raise HTTPException(status_code=404, detail=f"Region {region_id} not found")

        min_lon, min_lat, max_lon, max_lat = bounds
        return {
            "region_id": region_id,
            "bounds": {
                "min_longitude": min_lon,
                "min_latitude": min_lat,
                "max_longitude": max_lon,
                "max_latitude": max_lat,
            },
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{region_id}/centroid")
async def get_region_centroid(region_id: str):
    """Get the centroid of a region."""
    try:
        manager = get_region_manager()
        centroid = manager.get_region_centroid(region_id)

        if not centroid:
            raise HTTPException(status_code=404, detail=f"Region {region_id} not found")

        lon, lat = centroid
        return {"region_id": region_id, "centroid": {"longitude": lon, "latitude": lat}}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{region_id}/area")
async def get_region_area(region_id: str):
    """Get the area of a region in square kilometers."""
    try:
        manager = get_region_manager()
        area = manager.calculate_region_area(region_id)

        if area is None:
            raise HTTPException(status_code=404, detail=f"Region {region_id} not found")

        return {"region_id": region_id, "area_km2": area}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/point-in-region")
async def check_point_in_region(
    longitude: float,
    latitude: float,
    region_id: Optional[str] = None,
):
    """Check if a point is within a region."""
    try:
        manager = get_region_manager()

        if region_id:
            is_in = manager.point_in_region(longitude, latitude, region_id)
            return {
                "longitude": longitude,
                "latitude": latitude,
                "region_id": region_id,
                "is_in_region": is_in,
            }
        else:
            containing = manager.get_regions_containing_point(longitude, latitude)
            return {
                "longitude": longitude,
                "latitude": latitude,
                "containing_regions": containing,
                "count": len(containing),
            }

    except Exception as e:
        logger.error(f"Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
