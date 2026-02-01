"""
URMA Spatial Analysis Utilities

This module provides utilities for extracting and analyzing URMA weather data
for specific geospatial regions, including metropolitan areas and RTO regions.

Features:
- Spatial masking of URMA data for specific regions
- Statistical analysis (mean, median, variance) for regional weather data
- Time series analysis for multiple regions
- Visualization of regional weather patterns
"""

import numpy as np
import pandas as pd
import xarray as xr
import geopandas as gpd
import regionmask
from shapely.geometry import Point, Polygon, MultiPolygon
from shapely.prepared import prep
from typing import Dict, List, Optional, Tuple, Union, Any
from datetime import datetime, timedelta
import matplotlib.pyplot as plt
import seaborn as sns
import cartopy.crs as ccrs
import cartopy.feature as cfeature
from loguru import logger
import warnings
warnings.filterwarnings('ignore')

from .regions import get_region_manager


class URMASpatialAnalyzer:
    """Analyzes URMA weather data for specific geospatial regions."""
    
    def __init__(self, region_manager=None):
        """
        Initialize the URMA spatial analyzer.
        
        Args:
            region_manager: RegionManager instance. If None, will create one.
        """
        self.region_manager = region_manager or get_region_manager()
        self.region_cache = {}
        
    def create_spatial_mask(self, ds: xr.Dataset, region_geometry: Union[Polygon, MultiPolygon]) -> xr.DataArray:
        """
        Create a spatial mask for URMA data based on region geometry using regionmask.
        
        This follows the pattern from herbie_xarray_test.ipynb:
        1. Adjust longitude coordinates to -180/+180 range
        2. Set CRS for the dataset
        3. Create mask using regionmask.mask_geopandas()
        4. Return mask where 1 indicates points inside the region
        
        Args:
            ds: URMA xarray Dataset
            region_geometry: Shapely geometry (Polygon or MultiPolygon)
            
        Returns:
            xr.DataArray with integer mask (1 for points inside region, 0 for outside)
        """
        try:
            # Step 1: Adjust longitude coordinates to -180/+180 range (as in notebook cell 8)
            if 'longitude' in ds.coords:
                ds = ds.assign_coords(longitude=(((ds.longitude + 180) % 360) - 180))
                logger.debug("Adjusted longitude coordinates to -180/+180 range")
            
            # Step 2: Set CRS for the dataset (as in notebook cell 9)
            if hasattr(ds, 'rio'):
                ds.rio.write_crs("EPSG:4326", inplace=True)
                logger.debug("Set CRS to EPSG:4326")
            
            # Step 3: Convert geometry to GeoDataFrame for regionmask (following notebook pattern)
            if hasattr(region_geometry, 'geoms'):  # MultiPolygon
                geometries = list(region_geometry.geoms)
            else:  # Single Polygon
                geometries = [region_geometry]
            
            # Create GeoDataFrame with proper structure (like in notebook)
            # The notebook uses metropolitan_gdf directly, so we need to match that structure
            gdf = gpd.GeoDataFrame(geometry=geometries, crs="EPSG:4326")
            
            # Step 4: Create mask using regionmask (as in notebook cell 10)
            mask = regionmask.mask_geopandas(
                gdf,
                ds.longitude,
                ds.latitude
            )
            
            logger.info(f"Created spatial mask with regionmask: {mask.shape}")
            logger.debug(f"Mask unique values: {np.unique(mask.values)}")
            logger.debug(f"Points inside region: {(mask == 1).sum().values if hasattr(mask, 'values') else 'N/A'}")
            
            return mask
            
        except Exception as e:
            logger.error(f"Error creating spatial mask with regionmask: {e}")
            # Fallback to the vectorized approach
            return self._create_spatial_mask_fallback(ds, region_geometry)
    
    def create_spatial_mask_from_gdf(self, ds: xr.Dataset, region_gdf: gpd.GeoDataFrame) -> xr.DataArray:
        """
        Create a spatial mask for URMA data using a GeoDataFrame directly.
        
        This follows the exact pattern from herbie_xarray_test.ipynb:
        1. Adjust longitude coordinates to -180/+180 range
        2. Set CRS for the dataset
        3. Create mask using regionmask.mask_geopandas()
        
        Args:
            ds: URMA xarray Dataset
            region_gdf: GeoDataFrame containing the region geometry
            
        Returns:
            xr.DataArray with integer mask (1 for points inside region, 0 for outside)
        """
        try:
            # Step 1: Adjust longitude coordinates to -180/+180 range (as in notebook cell 8)
            if 'longitude' in ds.coords:
                ds = ds.assign_coords(longitude=(((ds.longitude + 180) % 360) - 180))
            
            # Step 2: Set CRS for the dataset (as in notebook cell 9)
            if hasattr(ds, 'rio'):
                ds.rio.write_crs("EPSG:4326", inplace=True)
            
            # Step 3: Create mask using regionmask (as in notebook cell 10)
            mask = regionmask.mask_geopandas(
                region_gdf,
                ds.longitude,
                ds.latitude
            )
            
            return mask
            
        except Exception as e:
            logger.error(f"Error creating spatial mask from GeoDataFrame: {e}")
            raise
    
    def _create_spatial_mask_fallback(self, ds: xr.Dataset, region_geometry: Union[Polygon, MultiPolygon]) -> xr.DataArray:
        """
        Fallback method for creating spatial mask using chunked vectorized operations.
        """
        try:
            from shapely.ops import transform
            from shapely.geometry import MultiPolygon
            
            # Get latitude and longitude coordinates
            if 'latitude' in ds.coords and 'longitude' in ds.coords:
                lat = ds.latitude
                lon = ds.longitude
            else:
                raise ValueError("Dataset must contain 'latitude' and 'longitude' coordinates")
            
            # Check if longitude is in 0-360 range (URMA convention) vs -180 to +180 (standard)
            lon_min, lon_max = float(lon.min()), float(lon.max())
            
            if lon_min > 180:  # URMA uses 0-360 longitude convention
                logger.info("URMA data uses 0-360 longitude convention, transforming geometry for fallback")
                
                # Transform geometry from -180/+180 to 0/360 longitude convention
                def transform_lon_180_to_360(geom):
                    """Transform longitude from -180/+180 to 0/360 convention"""
                    def shift_lon(x, y, z=None):
                        if x < 0:
                            x += 360
                        return (x, y) if z is None else (x, y, z)
                    return transform(shift_lon, geom)
                
                # Transform the geometry
                if hasattr(region_geometry, 'geoms'):  # MultiPolygon
                    transformed_geoms = [transform_lon_180_to_360(geom) for geom in region_geometry.geoms]
                    region_geometry = MultiPolygon(transformed_geoms)
                else:  # Single Polygon
                    region_geometry = transform_lon_180_to_360(region_geometry)
                
                logger.info(f"Transformed geometry bounds for fallback: {region_geometry.bounds}")
            
            # Convert to numpy arrays if they're xarray DataArrays
            if hasattr(lat, 'values'):
                lat = lat.values
            if hasattr(lon, 'values'):
                lon = lon.values
            
            # Create coordinate arrays
            if lat.ndim == 1 and lon.ndim == 1:
                lon_2d, lat_2d = np.meshgrid(lon, lat)
            else:
                lon_2d, lat_2d = lon, lat
            
            # Use chunked processing for large datasets to avoid memory issues
            chunk_size = 1000  # Process 1000 points at a time
            mask = np.zeros_like(lon_2d, dtype=bool)
            
            # Process in chunks
            for i in range(0, lon_2d.shape[0], chunk_size):
                for j in range(0, lon_2d.shape[1], chunk_size):
                    # Get chunk boundaries
                    i_end = min(i + chunk_size, lon_2d.shape[0])
                    j_end = min(j + chunk_size, lon_2d.shape[1])
                    
                    # Extract chunk coordinates
                    lon_chunk = lon_2d[i:i_end, j:j_end]
                    lat_chunk = lat_2d[i:i_end, j:j_end]
                    
                    # Flatten chunk coordinates
                    points = np.column_stack((lon_chunk.ravel(), lat_chunk.ravel()))
                    
                    # Use vectorized contains check
                    from shapely.vectorized import contains
                    mask_chunk = contains(region_geometry, points[:, 0], points[:, 1])
                    
                    # Reshape and assign to mask
                    mask[i:i_end, j:j_end] = mask_chunk.reshape(lon_chunk.shape)
            
            # Create xarray DataArray
            mask_da = xr.DataArray(
                mask,
                coords={'y': ds.y, 'x': ds.x} if 'y' in ds.coords and 'x' in ds.coords else None,
                dims=['y', 'x'] if 'y' in ds.coords and 'x' in ds.coords else None
            )
            
            return mask_da
            
        except Exception as e:
            logger.error(f"Error creating spatial mask fallback: {e}")
            raise
    
    def extract_regional_data(self, ds: xr.Dataset, region_id: str, 
                            variables: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Extract weather data for a specific region.
        
        Args:
            ds: URMA xarray Dataset
            region_id: Region identifier
            variables: List of variables to extract. If None, extracts all data variables.
            
        Returns:
            Dictionary containing regional data and statistics
        """
        try:
            # Get region geometry
            region_data = self.region_manager.get_region_by_id(region_id)
            if not region_data:
                raise ValueError(f"Region {region_id} not found")
            
            # Convert geometry to Shapely object
            geometry = self._geojson_to_shapely(region_data['geometry'])
            
            # Create spatial mask
            mask = self.create_spatial_mask(ds, geometry)
            
            # Select variables to process
            if variables is None:
                variables = list(ds.data_vars)
            
            regional_data = {
                'region_id': region_id,
                'region_name': region_data.get('name', region_id),
                'region_type': region_data.get('type', 'unknown'),
                'geometry': geometry,
                'mask': mask,
                'variables': {},
                'statistics': {},
                'extraction_time': datetime.utcnow()
            }
            
            # Extract data for each variable
            for var_name in variables:
                if var_name in ds.data_vars:
                    var_data = ds[var_name]
                    
                    # Apply mask (as in notebook cell 12: ds.where(mask == 1))
                    masked_data = var_data.where(mask == 1)
                    
                    # Calculate statistics
                    stats = self._calculate_variable_statistics(masked_data, var_name)
                    
                    regional_data['variables'][var_name] = {
                        'data': masked_data,
                        'masked_values': masked_data.where(mask == 1).values,
                        'valid_count': int((mask == 1).sum().values),
                        'total_count': int(mask.size),
                        'coverage_percentage': float((mask == 1).sum().values / mask.size * 100)
                    }
                    
                    regional_data['statistics'][var_name] = stats
            
            return regional_data
            
        except Exception as e:
            logger.error(f"Error extracting regional data for {region_id}: {e}")
            raise
    
    def _geojson_to_shapely(self, geojson_geom: Dict[str, Any]) -> Union[Polygon, MultiPolygon]:
        """Convert GeoJSON geometry to Shapely geometry."""
        geom_type = geojson_geom.get('type', '').lower()
        coordinates = geojson_geom.get('coordinates', [])
        
        if geom_type == 'polygon':
            return Polygon(coordinates[0])
        elif geom_type == 'multipolygon':
            polygons = [Polygon(poly[0]) for poly in coordinates]
            return MultiPolygon(polygons)
        else:
            raise ValueError(f"Unsupported geometry type: {geom_type}")
    
    def _calculate_variable_statistics(self, masked_data: xr.DataArray, var_name: str) -> Dict[str, float]:
        """Calculate comprehensive statistics for a masked variable."""
        try:
            # Get valid (non-NaN) values
            valid_data = masked_data.where(~np.isnan(masked_data))
            valid_values = valid_data.values[~np.isnan(valid_data.values)]
            
            if len(valid_values) == 0:
                return {
                    'count': 0,
                    'mean': np.nan,
                    'median': np.nan,
                    'std': np.nan,
                    'var': np.nan,
                    'min': np.nan,
                    'max': np.nan,
                    'q25': np.nan,
                    'q75': np.nan
                }
            
            stats = {
                'count': len(valid_values),
                'mean': float(np.mean(valid_values)),
                'median': float(np.median(valid_values)),
                'std': float(np.std(valid_values)),
                'var': float(np.var(valid_values)),
                'min': float(np.min(valid_values)),
                'max': float(np.max(valid_values)),
                'q25': float(np.percentile(valid_values, 25)),
                'q75': float(np.percentile(valid_values, 75))
            }
            
            # Add units if available
            if 'units' in masked_data.attrs:
                stats['units'] = masked_data.attrs['units']
            
            return stats
            
        except Exception as e:
            logger.error(f"Error calculating statistics for {var_name}: {e}")
            return {}
    
    def analyze_multiple_regions(self, ds: xr.Dataset, region_ids: List[str], 
                               variables: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Analyze weather data for multiple regions.
        
        Args:
            ds: URMA xarray Dataset
            region_ids: List of region identifiers
            variables: List of variables to analyze
            
        Returns:
            Dictionary containing analysis results for all regions
        """
        results = {
            'analysis_time': datetime.utcnow(),
            'total_regions': len(region_ids),
            'variables': variables or list(ds.data_vars),
            'regions': {}
        }
        
        for region_id in region_ids:
            try:
                logger.info(f"Analyzing region: {region_id}")
                regional_data = self.extract_regional_data(ds, region_id, variables)
                results['regions'][region_id] = regional_data
            except Exception as e:
                logger.error(f"Failed to analyze region {region_id}: {e}")
                results['regions'][region_id] = {'error': str(e)}
        
        return results
    
    def create_regional_summary_table(self, analysis_results: Dict[str, Any], 
                                    variable: str) -> pd.DataFrame:
        """
        Create a summary table of regional statistics for a specific variable.
        
        Args:
            analysis_results: Results from analyze_multiple_regions
            variable: Variable name to summarize
            
        Returns:
            pandas DataFrame with regional statistics
        """
        summary_data = []
        
        for region_id, region_data in analysis_results['regions'].items():
            if 'error' in region_data:
                continue
                
            if variable in region_data.get('statistics', {}):
                stats = region_data['statistics'][variable]
                summary_data.append({
                    'region_id': region_id,
                    'region_name': region_data.get('region_name', region_id),
                    'region_type': region_data.get('region_type', 'unknown'),
                    'count': stats.get('count', 0),
                    'mean': stats.get('mean', np.nan),
                    'median': stats.get('median', np.nan),
                    'std': stats.get('std', np.nan),
                    'var': stats.get('var', np.nan),
                    'min': stats.get('min', np.nan),
                    'max': stats.get('max', np.nan),
                    'coverage_%': region_data['variables'][variable]['coverage_percentage']
                })
        
        return pd.DataFrame(summary_data)
    
    def plot_regional_comparison(self, analysis_results: Dict[str, Any], 
                               variable: str, figsize: Tuple[int, int] = (15, 10)) -> plt.Figure:
        """
        Create a comparison plot of regional weather data.
        
        Args:
            analysis_results: Results from analyze_multiple_regions
            variable: Variable name to plot
            figsize: Figure size tuple
            
        Returns:
            matplotlib Figure object
        """
        # Create summary table
        summary_df = self.create_regional_summary_table(analysis_results, variable)
        
        if summary_df.empty:
            logger.warning(f"No data available for variable {variable}")
            return None
        
        # Create subplots
        fig, axes = plt.subplots(2, 2, figsize=figsize)
        fig.suptitle(f'Regional Analysis: {variable}', fontsize=16, fontweight='bold')
        
        # Plot 1: Mean values by region
        ax1 = axes[0, 0]
        summary_df_sorted = summary_df.sort_values('mean', ascending=False)
        bars1 = ax1.bar(range(len(summary_df_sorted)), summary_df_sorted['mean'])
        ax1.set_title('Mean Values by Region')
        ax1.set_xlabel('Region')
        ax1.set_ylabel(f'Mean {variable}')
        ax1.set_xticks(range(len(summary_df_sorted)))
        ax1.set_xticklabels(summary_df_sorted['region_name'], rotation=45, ha='right')
        
        # Add value labels on bars
        for i, bar in enumerate(bars1):
            height = bar.get_height()
            if not np.isnan(height):
                ax1.text(bar.get_x() + bar.get_width()/2., height,
                        f'{height:.2f}', ha='center', va='bottom', fontsize=8)
        
        # Plot 2: Standard deviation by region
        ax2 = axes[0, 1]
        bars2 = ax2.bar(range(len(summary_df_sorted)), summary_df_sorted['std'])
        ax2.set_title('Standard Deviation by Region')
        ax2.set_xlabel('Region')
        ax2.set_ylabel(f'Std Dev {variable}')
        ax2.set_xticks(range(len(summary_df_sorted)))
        ax2.set_xticklabels(summary_df_sorted['region_name'], rotation=45, ha='right')
        
        # Plot 3: Min-Max range by region
        ax3 = axes[1, 0]
        y_pos = range(len(summary_df_sorted))
        ax3.barh(y_pos, summary_df_sorted['max'] - summary_df_sorted['min'], 
                left=summary_df_sorted['min'], alpha=0.7)
        ax3.set_title('Min-Max Range by Region')
        ax3.set_xlabel(f'{variable} Range')
        ax3.set_yticks(y_pos)
        ax3.set_yticklabels(summary_df_sorted['region_name'])
        
        # Plot 4: Coverage percentage
        ax4 = axes[1, 1]
        bars4 = ax4.bar(range(len(summary_df_sorted)), summary_df_sorted['coverage_%'])
        ax4.set_title('Data Coverage by Region')
        ax4.set_xlabel('Region')
        ax4.set_ylabel('Coverage %')
        ax4.set_xticks(range(len(summary_df_sorted)))
        ax4.set_xticklabels(summary_df_sorted['region_name'], rotation=45, ha='right')
        ax4.set_ylim(0, 100)
        
        plt.tight_layout()
        return fig
    
    def plot_regional_map(self, ds: xr.Dataset, region_ids: List[str], 
                         variable: str, figsize: Tuple[int, int] = (15, 10)) -> plt.Figure:
        """
        Create a map showing regional weather data.
        
        Args:
            ds: URMA xarray Dataset
            region_ids: List of region identifiers
            variable: Variable name to plot
            figsize: Figure size tuple
            
        Returns:
            matplotlib Figure object
        """
        if variable not in ds.data_vars:
            logger.error(f"Variable {variable} not found in dataset")
            return None
        
        # Create figure
        fig = plt.figure(figsize=figsize)
        ax = plt.axes(projection=ccrs.LambertConformal(central_longitude=-100, central_latitude=40))
        
        # Add map features
        ax.add_feature(cfeature.COASTLINE, linewidth=0.5)
        ax.add_feature(cfeature.BORDERS, linewidth=0.5)
        ax.add_feature(cfeature.STATES, linewidth=0.3)
        ax.add_feature(cfeature.OCEAN, color='lightblue', alpha=0.3)
        ax.add_feature(cfeature.LAND, color='lightgray', alpha=0.3)
        
        # Plot the weather data
        data_var = ds[variable]
        if 'latitude' in ds.coords and 'longitude' in ds.coords:
            lat = ds.latitude
            lon = ds.longitude
            
            if lat.ndim == 1 and lon.ndim == 1:
                lon_2d, lat_2d = np.meshgrid(lon, lat)
            else:
                lon_2d, lat_2d = lon, lat
            
            # Plot with contourf
            im = ax.contourf(lon_2d, lat_2d, data_var.values, 
                            transform=ccrs.PlateCarree(), 
                            levels=20, cmap='viridis', alpha=0.8)
            
            # Add colorbar
            cbar = plt.colorbar(im, ax=ax, orientation='horizontal', 
                               pad=0.05, shrink=0.8, aspect=30)
            
            # Set colorbar label
            units = data_var.units if 'units' in data_var.attrs else ''
            cbar.set_label(f'{variable} ({units})', fontsize=12)
        
        # Overlay region boundaries
        for region_id in region_ids:
            try:
                region_data = self.region_manager.get_region_by_id(region_id)
                if region_data:
                    geometry = self._geojson_to_shapely(region_data['geometry'])
                    
                    # Plot region boundary
                    if hasattr(geometry, 'geoms'):  # MultiPolygon
                        for geom in geometry.geoms:
                            x, y = geom.exterior.xy
                            ax.plot(x, y, 'r-', linewidth=2, transform=ccrs.PlateCarree())
                    else:  # Polygon
                        x, y = geometry.exterior.xy
                        ax.plot(x, y, 'r-', linewidth=2, transform=ccrs.PlateCarree())
                    
                    # Add region label
                    centroid = geometry.centroid
                    ax.text(centroid.x, centroid.y, region_data.get('name', region_id),
                           transform=ccrs.PlateCarree(), fontsize=10, fontweight='bold',
                           ha='center', va='center', bbox=dict(boxstyle='round,pad=0.3', 
                           facecolor='white', alpha=0.8))
            except Exception as e:
                logger.warning(f"Could not plot region {region_id}: {e}")
        
        # Set extent to focus on CONUS
        ax.set_extent([-125, -65, 20, 50], crs=ccrs.PlateCarree())
        
        # Add gridlines
        gl = ax.gridlines(crs=ccrs.PlateCarree(), draw_labels=True,
                         linewidth=0.5, color='gray', alpha=0.5, linestyle='--')
        gl.top_labels = False
        gl.right_labels = False
        
        # Add title
        long_name = data_var.long_name if 'long_name' in data_var.attrs else variable
        plt.title(f'URMA: {long_name} with Regional Boundaries', fontsize=14, fontweight='bold')
        
        plt.tight_layout()
        return fig
    
    def analyze_time_series(self, urma_datasets_list: List[xr.Dataset], 
                           region_ids: List[str], variables: List[str],
                           timestamps: List[datetime]) -> Dict[str, Any]:
        """
        Analyze time series of URMA data for multiple regions.
        
        Args:
            urma_datasets_list: List of URMA datasets (one per time step)
            region_ids: List of region identifiers
            variables: List of variables to analyze
            timestamps: List of timestamps corresponding to datasets
            
        Returns:
            Dictionary containing time series analysis results
        """
        try:
            logger.info(f"Starting time series analysis for {len(region_ids)} regions over {len(timestamps)} time steps")
            
            results = {
                'analysis_time': datetime.utcnow(),
                'timestamps': timestamps,
                'regions': {},
                'time_series_data': {},
                'temporal_statistics': {}
            }
            
            # Process each region
            for region_id in region_ids:
                logger.info(f"Processing time series for region: {region_id}")
                
                region_data = self.region_manager.get_region_by_id(region_id)
                if not region_data:
                    logger.warning(f"Region {region_id} not found, skipping")
                    continue
                
                # Convert geometry to Shapely object
                geometry = self._geojson_to_shapely(region_data['geometry'])
                
                # Extract time series data for this region
                region_time_series = {
                    'region_id': region_id,
                    'region_name': region_data.get('name', region_id),
                    'region_type': region_data.get('type', 'unknown'),
                    'geometry': geometry,
                    'variables': {}
                }
                
                # Process each variable
                for variable in variables:
                    time_series_values = []
                    valid_timestamps = []
                    
                    # Extract data for each time step
                    for i, ds in enumerate(urma_datasets_list):
                        if variable in ds.data_vars:
                            try:
                                # Create spatial mask
                                mask = self.create_spatial_mask(ds, geometry)
                                
                                # Extract regional data
                                var_data = ds[variable]
                                masked_data = var_data.where(mask == 1)
                                
                                # Calculate regional mean for this time step
                                valid_data = masked_data.where(~np.isnan(masked_data))
                                valid_values = valid_data.values[~np.isnan(valid_data.values)]
                                
                                if len(valid_values) > 0:
                                    regional_mean = np.mean(valid_values)
                                    time_series_values.append(regional_mean)
                                    valid_timestamps.append(timestamps[i])
                                
                            except Exception as e:
                                logger.warning(f"Error processing {variable} at time {timestamps[i]}: {e}")
                                continue
                    
                    if time_series_values:
                        region_time_series['variables'][variable] = {
                            'values': time_series_values,
                            'timestamps': valid_timestamps,
                            'units': ds[variable].attrs.get('units', '') if variable in ds.data_vars else ''
                        }
                        
                        # Calculate temporal statistics
                        temporal_stats = self._calculate_temporal_statistics(time_series_values, variable)
                        region_time_series['temporal_statistics'] = region_time_series.get('temporal_statistics', {})
                        region_time_series['temporal_statistics'][variable] = temporal_stats
                
                results['regions'][region_id] = region_time_series
                
                # Store time series data for easy access
                for variable in variables:
                    if variable in region_time_series['variables']:
                        if variable not in results['time_series_data']:
                            results['time_series_data'][variable] = {}
                        results['time_series_data'][variable][region_id] = region_time_series['variables'][variable]
            
            # Calculate cross-region temporal statistics
            results['temporal_statistics'] = self._calculate_cross_region_temporal_stats(results)
            
            logger.info(f"Time series analysis completed for {len(results['regions'])} regions")
            return results
            
        except Exception as e:
            logger.error(f"Error in time series analysis: {e}")
            raise
    
    def _calculate_temporal_statistics(self, time_series_values: List[float], variable: str) -> Dict[str, float]:
        """Calculate temporal statistics for a time series."""
        if not time_series_values:
            return {}
        
        values = np.array(time_series_values)
        
        stats = {
            'temporal_mean': float(np.mean(values)),
            'temporal_median': float(np.median(values)),
            'temporal_std': float(np.std(values)),
            'temporal_var': float(np.var(values)),
            'temporal_min': float(np.min(values)),
            'temporal_max': float(np.max(values)),
            'temporal_range': float(np.max(values) - np.min(values)),
            'temporal_q25': float(np.percentile(values, 25)),
            'temporal_q75': float(np.percentile(values, 75)),
            'temporal_iqr': float(np.percentile(values, 75) - np.percentile(values, 25)),
            'data_points': len(values)
        }
        
        return stats
    
    def _calculate_cross_region_temporal_stats(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate cross-region temporal statistics."""
        cross_region_stats = {}
        
        for variable in results.get('time_series_data', {}):
            all_values = []
            region_means = []
            
            for region_id, region_data in results['time_series_data'][variable].items():
                values = region_data['values']
                all_values.extend(values)
                region_means.append(np.mean(values))
            
            if all_values:
                cross_region_stats[variable] = {
                    'overall_temporal_mean': float(np.mean(all_values)),
                    'overall_temporal_std': float(np.std(all_values)),
                    'region_mean_variability': float(np.std(region_means)),
                    'total_data_points': len(all_values),
                    'regions_analyzed': len(region_means)
                }
        
        return cross_region_stats
    
    def create_time_series_summary_table(self, time_series_results: Dict[str, Any], 
                                       variable: str) -> pd.DataFrame:
        """Create a summary table of temporal statistics for a specific variable."""
        summary_data = []
        
        for region_id, region_data in time_series_results['regions'].items():
            if 'temporal_statistics' in region_data and variable in region_data['temporal_statistics']:
                stats = region_data['temporal_statistics'][variable]
                summary_data.append({
                    'region_id': region_id,
                    'region_name': region_data.get('region_name', region_id),
                    'region_type': region_data.get('region_type', 'unknown'),
                    'temporal_mean': stats.get('temporal_mean', np.nan),
                    'temporal_median': stats.get('temporal_median', np.nan),
                    'temporal_std': stats.get('temporal_std', np.nan),
                    'temporal_var': stats.get('temporal_var', np.nan),
                    'temporal_min': stats.get('temporal_min', np.nan),
                    'temporal_max': stats.get('temporal_max', np.nan),
                    'temporal_range': stats.get('temporal_range', np.nan),
                    'data_points': stats.get('data_points', 0)
                })
        
        return pd.DataFrame(summary_data)
    
    def plot_time_series(self, time_series_results: Dict[str, Any], 
                        variable: str, figsize: Tuple[int, int] = (15, 10)) -> plt.Figure:
        """Create time series plots for regional weather data."""
        if variable not in time_series_results.get('time_series_data', {}):
            logger.error(f"Variable {variable} not found in time series data")
            return None
        
        # Get time series data
        ts_data = time_series_results['time_series_data'][variable]
        
        # Create figure
        fig, axes = plt.subplots(2, 2, figsize=figsize)
        fig.suptitle(f'Time Series Analysis: {variable}', fontsize=16, fontweight='bold')
        
        # Plot 1: All regions time series
        ax1 = axes[0, 0]
        for region_id, region_data in ts_data.items():
            timestamps = region_data['timestamps']
            values = region_data['values']
            region_name = time_series_results['regions'][region_id]['region_name']
            
            ax1.plot(timestamps, values, label=region_name, marker='o', markersize=3)
        
        ax1.set_title('Time Series - All Regions')
        ax1.set_xlabel('Time')
        ax1.set_ylabel(f'{variable}')
        ax1.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
        ax1.grid(True, alpha=0.3)
        
        # Plot 2: Regional means comparison
        ax2 = axes[0, 1]
        region_means = []
        region_names = []
        
        for region_id, region_data in ts_data.items():
            region_means.append(np.mean(region_data['values']))
            region_names.append(time_series_results['regions'][region_id]['region_name'])
        
        bars = ax2.bar(range(len(region_means)), region_means)
        ax2.set_title('Temporal Mean by Region')
        ax2.set_xlabel('Region')
        ax2.set_ylabel(f'Mean {variable}')
        ax2.set_xticks(range(len(region_names)))
        ax2.set_xticklabels(region_names, rotation=45, ha='right')
        
        # Add value labels on bars
        for i, bar in enumerate(bars):
            height = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width()/2., height,
                    f'{height:.2f}', ha='center', va='bottom', fontsize=8)
        
        # Plot 3: Temporal variability (std) by region
        ax3 = axes[1, 0]
        region_stds = []
        
        for region_id, region_data in ts_data.items():
            region_stds.append(np.std(region_data['values']))
        
        bars = ax3.bar(range(len(region_stds)), region_stds)
        ax3.set_title('Temporal Variability by Region')
        ax3.set_xlabel('Region')
        ax3.set_ylabel(f'Std Dev {variable}')
        ax3.set_xticks(range(len(region_names)))
        ax3.set_xticklabels(region_names, rotation=45, ha='right')
        
        # Plot 4: Box plot of temporal distribution
        ax4 = axes[1, 1]
        box_data = []
        box_labels = []
        
        for region_id, region_data in ts_data.items():
            box_data.append(region_data['values'])
            box_labels.append(time_series_results['regions'][region_id]['region_name'])
        
        ax4.boxplot(box_data, labels=box_labels)
        ax4.set_title('Temporal Distribution by Region')
        ax4.set_xlabel('Region')
        ax4.set_ylabel(f'{variable}')
        ax4.tick_params(axis='x', rotation=45)
        
        plt.tight_layout()
        return fig
    
    def plot_regional_temperature_trends(self, time_series_results: Dict[str, Any], 
                                       figsize: Tuple[int, int] = (16, 12)) -> plt.Figure:
        """Create specialized temperature trend plots."""
        if 't2m' not in time_series_results.get('time_series_data', {}):
            logger.error("Temperature data (t2m) not found in time series results")
            return None
        
        ts_data = time_series_results['time_series_data']['t2m']
        
        # Convert to Celsius
        ts_data_celsius = {}
        for region_id, region_data in ts_data.items():
            ts_data_celsius[region_id] = {
                'timestamps': region_data['timestamps'],
                'values': [v - 273.15 for v in region_data['values']],  # Convert K to C
                'units': '°C'
            }
        
        # Create figure
        fig, axes = plt.subplots(2, 2, figsize=figsize)
        fig.suptitle('Temperature Trends Analysis', fontsize=16, fontweight='bold')
        
        # Plot 1: Temperature time series
        ax1 = axes[0, 0]
        for region_id, region_data in ts_data_celsius.items():
            timestamps = region_data['timestamps']
            values = region_data['values']
            region_name = time_series_results['regions'][region_id]['region_name']
            
            ax1.plot(timestamps, values, label=region_name, marker='o', markersize=4, linewidth=2)
        
        ax1.set_title('Temperature Time Series')
        ax1.set_xlabel('Time')
        ax1.set_ylabel('Temperature (°C)')
        ax1.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
        ax1.grid(True, alpha=0.3)
        
        # Plot 2: Temperature range by region
        ax2 = axes[0, 1]
        temp_ranges = []
        region_names = []
        
        for region_id, region_data in ts_data_celsius.items():
            values = region_data['values']
            temp_ranges.append(max(values) - min(values))
            region_names.append(time_series_results['regions'][region_id]['region_name'])
        
        bars = ax2.bar(range(len(temp_ranges)), temp_ranges)
        ax2.set_title('Temperature Range by Region')
        ax2.set_xlabel('Region')
        ax2.set_ylabel('Temperature Range (°C)')
        ax2.set_xticks(range(len(region_names)))
        ax2.set_xticklabels(region_names, rotation=45, ha='right')
        
        # Add value labels
        for i, bar in enumerate(bars):
            height = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width()/2., height,
                    f'{height:.1f}°C', ha='center', va='bottom', fontsize=9)
        
        # Plot 3: Temperature variability (std) by region
        ax3 = axes[1, 0]
        temp_stds = []
        
        for region_id, region_data in ts_data_celsius.items():
            temp_stds.append(np.std(region_data['values']))
        
        bars = ax3.bar(range(len(temp_stds)), temp_stds)
        ax3.set_title('Temperature Variability by Region')
        ax3.set_xlabel('Region')
        ax3.set_ylabel('Temperature Std Dev (°C)')
        ax3.set_xticks(range(len(region_names)))
        ax3.set_xticklabels(region_names, rotation=45, ha='right')
        
        # Plot 4: Heat map of temperatures over time
        ax4 = axes[1, 1]
        
        # Create heatmap data
        all_timestamps = set()
        for region_data in ts_data_celsius.values():
            all_timestamps.update(region_data['timestamps'])
        
        all_timestamps = sorted(list(all_timestamps))
        heatmap_data = []
        
        for region_id in ts_data_celsius.keys():
            region_data = ts_data_celsius[region_id]
            region_values = []
            
            for ts in all_timestamps:
                if ts in region_data['timestamps']:
                    idx = region_data['timestamps'].index(ts)
                    region_values.append(region_data['values'][idx])
                else:
                    region_values.append(np.nan)
            
            heatmap_data.append(region_values)
        
        # Plot heatmap
        im = ax4.imshow(heatmap_data, cmap='RdYlBu_r', aspect='auto')
        ax4.set_title('Temperature Heatmap')
        ax4.set_xlabel('Time Step')
        ax4.set_ylabel('Region')
        ax4.set_yticks(range(len(region_names)))
        ax4.set_yticklabels(region_names)
        
        # Add colorbar
        cbar = plt.colorbar(im, ax=ax4)
        cbar.set_label('Temperature (°C)')
        
        plt.tight_layout()
        return fig


def get_urma_analyzer(region_manager=None) -> URMASpatialAnalyzer:
    """Get a URMA spatial analyzer instance."""
    return URMASpatialAnalyzer(region_manager)
