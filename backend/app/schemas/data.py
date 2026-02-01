"""
Pydantic schemas for data validation and API responses.
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


class ForecastRequest(BaseModel):
    """Request model for forecast data ingestion."""
    
    model: str = Field(..., description="Forecast model name")
    variable: str = Field(..., description="Weather variable (temperature, wind, precipitation)")
    region_id: Optional[str] = Field(None, description="Geographic region ID")
    start_time: datetime = Field(..., description="Start time for forecast")
    end_time: datetime = Field(..., description="End time for forecast")
    data: List[Dict[str, Any]] = Field(..., description="Forecast data points")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")


class ObservationRequest(BaseModel):
    """Request model for observation data ingestion."""
    
    variable: str = Field(..., description="Weather variable")
    region_id: Optional[str] = Field(None, description="Geographic region ID")
    timestamp: datetime = Field(..., description="Observation timestamp")
    latitude: Optional[float] = Field(None, description="Latitude")
    longitude: Optional[float] = Field(None, description="Longitude")
    value: float = Field(..., description="Observed value")
    units: str = Field(..., description="Units of measurement")
    source: str = Field(..., description="Data source")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")


class HistoricalRequest(BaseModel):
    """Request model for historical data retrieval."""
    
    variable: str = Field(..., description="Weather variable")
    region_id: Optional[str] = Field(None, description="Geographic region ID")
    start_time: datetime = Field(..., description="Start time")
    end_time: datetime = Field(..., description="End time")
    latitude: Optional[float] = Field(None, description="Latitude")
    longitude: Optional[float] = Field(None, description="Longitude")


class WeatherDataPoint(BaseModel):
    """Individual weather data point."""
    
    timestamp: datetime = Field(..., description="Data timestamp")
    latitude: Optional[float] = Field(None, description="Latitude")
    longitude: Optional[float] = Field(None, description="Longitude")
    value: float = Field(..., description="Weather value")
    units: str = Field(..., description="Units of measurement")


class WeatherDataResponse(BaseModel):
    """Response model for weather data."""
    
    model: str = Field(..., description="Data model or source")
    variable: str = Field(..., description="Weather variable")
    region_id: Optional[str] = Field(None, description="Geographic region ID")
    start_time: datetime = Field(..., description="Start time")
    end_time: datetime = Field(..., description="End time")
    data: List[WeatherDataPoint] = Field(..., description="Weather data points")
    metadata: Dict[str, Any] = Field(..., description="Data metadata")


class DataIngestionResponse(BaseModel):
    """Response model for data ingestion operations."""
    
    message: str = Field(..., description="Operation message")
    job_id: Optional[str] = Field(None, description="Job ID for async operations")
    status: str = Field(..., description="Operation status")
    records_processed: Optional[int] = Field(None, description="Number of records processed")
    errors: Optional[List[str]] = Field(None, description="List of errors if any")


class DataUpdateResponse(BaseModel):
    """Response model for data update operations."""
    
    message: str = Field(..., description="Update message")
    status: str = Field(..., description="Update status")
    records_updated: Optional[int] = Field(None, description="Number of records updated")


class DataDeleteResponse(BaseModel):
    """Response model for data deletion operations."""
    
    message: str = Field(..., description="Deletion message")
    data_id: str = Field(..., description="ID of deleted data")
    status: str = Field(..., description="Deletion status")


class URMARegionalQueryRequest(BaseModel):
    """Request model for URMA regional statistics queries."""
    
    start_date: datetime = Field(..., description="Start date for the query")
    end_date: datetime = Field(..., description="End date for the query")
    region_id: str = Field(..., description="Region identifier (e.g., 'metro_1' for Houston)")
    variables: List[str] = Field(default=['temperature'], description="List of weather variables to query")
    frequency: str = Field(default='1H', description="Data frequency ('1H', '3H', '6H', '1D')")


class URMARegionalStatsPoint(BaseModel):
    """Individual regional statistics data point."""
    
    timestamp: datetime = Field(..., description="Data timestamp")
    region_id: str = Field(..., description="Region identifier")
    region_name: str = Field(..., description="Region name")
    variable: str = Field(..., description="Weather variable name")
    mean: float = Field(..., description="Mean value")
    median: float = Field(..., description="Median value")
    variance: float = Field(..., description="Variance value")
    units: str = Field(..., description="Units of measurement")
    valid_points: int = Field(..., description="Number of valid data points")
    total_points: int = Field(..., description="Total number of grid points")
    coverage_percentage: float = Field(..., description="Percentage of region covered by data")


class URMARegionalStatsResponse(BaseModel):
    """Response model for URMA regional statistics queries."""
    
    query_info: Dict[str, Any] = Field(..., description="Query parameters and metadata")
    region_info: Dict[str, Any] = Field(..., description="Region information")
    data: List[URMARegionalStatsPoint] = Field(..., description="Regional statistics data points")
    summary: Dict[str, Any] = Field(..., description="Summary statistics")
    metadata: Dict[str, Any] = Field(..., description="Additional metadata")


