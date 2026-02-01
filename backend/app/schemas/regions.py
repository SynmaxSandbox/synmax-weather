"""
Pydantic schemas for geographic regions.
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


class RegionGeometry(BaseModel):
    """Geographic geometry for regions."""
    
    type: str = Field(..., description="Geometry type (Polygon, MultiPolygon, etc.)")
    coordinates: List[List[List[float]]] = Field(..., description="Geometry coordinates")


class RegionMetadata(BaseModel):
    """Metadata for geographic regions."""
    
    population: Optional[int] = Field(None, description="Population count")
    timezone: Optional[str] = Field(None, description="Timezone identifier")
    hub_type: Optional[str] = Field(None, description="Type of trading hub")
    area_km2: Optional[float] = Field(None, description="Area in square kilometers")
    description: Optional[str] = Field(None, description="Region description")


class RegionResponse(BaseModel):
    """Response model for a single geographic region."""
    
    id: str = Field(..., description="Region identifier")
    name: str = Field(..., description="Region name")
    type: str = Field(..., description="Region type (metropolitan, trading_hub, shipping, port)")
    country: str = Field(..., description="Country code")
    geometry: RegionGeometry = Field(..., description="Geographic geometry")
    metadata: Optional[RegionMetadata] = Field(None, description="Region metadata")
    created_at: Optional[datetime] = Field(None, description="Creation timestamp")
    updated_at: Optional[datetime] = Field(None, description="Last update timestamp")


class RegionListResponse(BaseModel):
    """Response model for a list of geographic regions."""
    
    regions: List[RegionResponse] = Field(..., description="List of regions")
    total: int = Field(..., description="Total number of regions")
    region_type: Optional[str] = Field(None, description="Filtered region type")
    country: Optional[str] = Field(None, description="Filtered country")


class RegionWeatherRequest(BaseModel):
    """Request model for region-specific weather data."""
    
    region_id: str = Field(..., description="Region identifier")
    variable: str = Field(..., description="Weather variable")
    start_time: Optional[datetime] = Field(None, description="Start time")
    end_time: Optional[datetime] = Field(None, description="End time")


class RegionWeatherResponse(BaseModel):
    """Response model for region-specific weather data."""
    
    region_id: str = Field(..., description="Region identifier")
    variable: str = Field(..., description="Weather variable")
    data: List[Dict[str, Any]] = Field(..., description="Weather data for the region")
    metadata: Dict[str, Any] = Field(..., description="Data metadata")
    region_info: Optional[RegionResponse] = Field(None, description="Region information")


