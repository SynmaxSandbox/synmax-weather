"""
URMA Query Engine for Regional Weather Data Analysis

This module provides utilities for querying URMA weather data from Herbie
for specific city polygons over date ranges, calculating regional statistics.

Features:
- Date range queries with configurable frequency
- Regional statistics calculation (mean, median, variance) from masked data
- Integration with existing RegionManager and URMASpatialAnalyzer
- Support for multiple weather variables
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional, Union, Any, Tuple
import pandas as pd
import numpy as np
import xarray as xr
from loguru import logger
import warnings
import sys
import os
from contextlib import contextmanager
warnings.filterwarnings('ignore')

# Import tqdm for progress bars
try:
    from tqdm import tqdm
    from tqdm.notebook import tqdm as tqdm_notebook
    TQDM_AVAILABLE = True
except ImportError:
    TQDM_AVAILABLE = False
    logger.warning("tqdm not available - progress bars will be disabled")

# Import Herbie for weather data access
try:
    from herbie import Herbie
    HERBIE_AVAILABLE = True
except ImportError:
    HERBIE_AVAILABLE = False
    logger.warning("Herbie not available - URMA data access will be limited")

@contextmanager
def suppress_stdout_stderr():
    """Context manager to suppress stdout and stderr output."""
    with open(os.devnull, "w") as devnull:
        old_stdout = sys.stdout
        old_stderr = sys.stderr
        sys.stdout = devnull
        sys.stderr = devnull
        try:
            yield
        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr

@contextmanager
def capture_herbie_messages():
    """Context manager to capture Herbie messages separately from progress bar."""
    from io import StringIO
    
    # Store original stdout and stderr
    old_stdout = sys.stdout
    old_stderr = sys.stderr
    
    # Create string buffers to capture output
    stdout_capture = StringIO()
    stderr_capture = StringIO()
    
    try:
        # Redirect stdout and stderr to our buffers
        sys.stdout = stdout_capture
        sys.stderr = stderr_capture
        yield stdout_capture, stderr_capture
    finally:
        # Restore original stdout and stderr
        sys.stdout = old_stdout
        sys.stderr = old_stderr

# Import existing utilities
from .regions import get_region_manager
from .urma_spatial_analysis import get_urma_analyzer
from .kerchunk_store import get_kerchunk_store


class URMAQueryEngine:
    """
    Engine for querying URMA weather data for specific regions over time periods.
    
    This class handles:
    - Date range queries with configurable frequency
    - Regional statistics calculation from masked data
    - Integration with Herbie for data downloads
    """
    
    def __init__(self, config_path: str = "data_config.yaml"):
        """
        Initialize the URMA query engine.
        
        Args:
            config_path: Path to configuration file
        """
        if not HERBIE_AVAILABLE:
            raise ImportError("Herbie is required for URMA data access. Install with: pip install herbie-data")
        
        self.region_manager = get_region_manager()
        self.spatial_analyzer = get_urma_analyzer(self.region_manager)
        
        # Default URMA configuration
        self.model = 'urma'
        self.product = 'anl'  # analysis data
        self.fxx = 0  # analysis hour
        
        # Available URMA variables (mapped from friendly names to GRIB search strings)
        self.available_variables = {
            'temperature': 'TMP:2 m',
            't2m': 'TMP:2 m',
            'dewpoint': 'DPT:2 m',
            'dpt': 'DPT:2 m',
            'd2m': 'DPT:2 m',
            'humidity': 'SPFH:2 m',
            'specific_humidity': 'SPFH:2 m',
            'spfh': 'SPFH:2 m',
            'u_wind': 'UGRD:10 m',
            'ugrd': 'UGRD:10 m',
            'v_wind': 'VGRD:10 m',
            'vgrd': 'VGRD:10 m',
            'wind_speed': 'WIND:10 m',
            'wind': 'WIND:10 m',
            'wind_direction': 'WDIR:10 m',
            'wdir': 'WDIR:10 m',
            'wind_gust': 'GUST:10 m',
            'gust': 'GUST:10 m',
            'pressure': 'PRES:surface',
            'surface_pressure': 'PRES:surface',
            'pres': 'PRES:surface',
            'visibility': 'VIS:surface',
            'vis': 'VIS:surface',
            'cloud_ceiling': 'CEIL:cloud',
            'ceil': 'CEIL:cloud',
            'cloud_cover': 'TCDC:entire',
            'tcdc': 'TCDC:entire',
            'wave_height': 'HTSGW:surface',
            'htsgw': 'HTSGW:surface',
            'geopotential_height': 'HGT:surface',
            'hgt': 'HGT:surface',
        }
        
        logger.info("URMA Query Engine initialized successfully")
    
    def query_urma_timeseries(self, 
                            start_date: Union[str, datetime],
                            end_date: Union[str, datetime],
                            region_id: str,
                            variables: List[str] = None,
                            freq: str = '1H') -> pd.DataFrame:
        """
        Query URMA data for a specific region over a date range.
        
        Args:
            start_date: Start date (string or datetime)
            end_date: End date (string or datetime)
            region_id: Region identifier (e.g., 'metro_1' for Houston)
            variables: List of variables to query (default: ['temperature'])
            freq: Frequency for data points ('1H', '3H', '6H', '1D')
            
        Returns:
            pandas DataFrame with columns: [timestamp, region_id, region_name, variable, mean, median, variance, units]
        """
        try:
            # Parse dates
            if isinstance(start_date, str):
                start_date = pd.to_datetime(start_date)
            if isinstance(end_date, str):
                end_date = pd.to_datetime(end_date)
            
            # Validate date range
            if start_date >= end_date:
                raise ValueError("start_date must be before end_date")
            
            # Check date range limits (max 90 days to prevent abuse)
            max_days = 90
            if (end_date - start_date).days > max_days:
                raise ValueError(f"Date range cannot exceed {max_days} days")
            
            # Set default variables
            if variables is None:
                variables = ['temperature']
            
            # Normalize variable names
            normalized_vars = self._normalize_variables(variables)
            
            # Get region information
            region_data = self.region_manager.get_region_by_id(region_id)
            if not region_data:
                raise ValueError(f"Region {region_id} not found")
            
            region_name = region_data.get('name', region_id)
            
            # Generate timestamp list
            timestamps = pd.date_range(start=start_date, end=end_date, freq=freq)
            
            # Initialize message collectors
            herbie_messages = []
            error_messages = []
            
            # Process each timestamp with progress bar
            results = []
            successful_timestamps = 0
            
            # Create progress bar with dynamic descriptions
            if TQDM_AVAILABLE:
                progress_bar = tqdm(
                    timestamps, 
                    desc=f"Querying {region_name} URMA data",
                    unit="timestamp",
                    ncols=100,
                    leave=True
                )
            else:
                progress_bar = timestamps
            
            for timestamp in progress_bar:
                try:
                    # Update progress bar description dynamically
                    if TQDM_AVAILABLE:
                        progress_bar.set_description(f"Processing {timestamp.strftime('%Y-%m-%d %H:%M')}")
                    
                    # Fetch URMA data for this timestamp with requested variables
                    ds, found_msg, error_msg = self._fetch_urma_data(timestamp, normalized_vars, progress_bar=progress_bar)
                    
                    # Collect messages for later display
                    if found_msg:
                        herbie_messages.append(found_msg)
                    if error_msg:
                        error_messages.append(error_msg)
                    
                    if ds is None:
                        continue
                    
                    # Calculate regional statistics
                    regional_stats = self._calculate_regional_stats(
                        ds, region_data, normalized_vars
                    )
                    
                    # Add timestamp and region info to results
                    for var_name, stats in regional_stats.items():
                        results.append({
                            'timestamp': timestamp,
                            'region_id': region_id,
                            'region_name': region_name,
                            'variable': var_name,
                            'mean': stats['mean'],
                            'median': stats['median'],
                            'variance': stats['variance'],
                            'units': stats['units'],
                            'valid_points': stats['valid_points'],
                            'total_points': stats['total_points'],
                            'coverage_percentage': stats['coverage_percentage']
                        })
                    
                    successful_timestamps += 1
                    
                except Exception as e:
                    logger.error(f"Error processing timestamp {timestamp} for region {region_id}: {e}")
                    continue
            
            # Create DataFrame
            df = pd.DataFrame(results)
            
            if df.empty:
                return df
            
            # Sort by timestamp and variable
            df = df.sort_values(['timestamp', 'variable']).reset_index(drop=True)
            
            # Display collected messages after progress bar completion
            self._display_collected_messages(herbie_messages, error_messages, successful_timestamps, len(timestamps))
            
            return df
            
        except Exception as e:
            logger.error(f"Error in URMA timeseries query: {e}")
            raise
    
    def _display_collected_messages(self, herbie_messages: List[str], error_messages: List[str], 
                                  successful_timestamps: int, total_timestamps: int):
        """Display collected Herbie messages and errors after progress bar completion."""
        if herbie_messages or error_messages:
            print()  # Add a newline after progress bar
            
            # Display summary
            print(f"📊 Query Summary: {successful_timestamps}/{total_timestamps} timestamps processed successfully")
            
            # Display Herbie "Found" messages
            if herbie_messages:
                print(f"\n✅ Herbie Data Sources Found ({len(herbie_messages)} files):")
                for i, msg in enumerate(herbie_messages, 1):
                    # Clean up the message to remove ANSI color codes for cleaner display
                    clean_msg = self._clean_ansi_codes(msg)
                    print(f"  {i:2d}. {clean_msg}")
            
            # Display error messages
            if error_messages:
                print(f"\n❌ Errors Encountered ({len(error_messages)} errors):")
                for i, msg in enumerate(error_messages, 1):
                    print(f"  {i:2d}. {msg}")
            
            print()  # Add final newline
    
    def _clean_ansi_codes(self, text: str) -> str:
        """Remove ANSI color codes from text for cleaner display."""
        import re
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        return ansi_escape.sub('', text)
    
    def _normalize_variables(self, variables: List[str]) -> List[str]:
        """Normalize variable names to Herbie format."""
        normalized = []
        for var in variables:
            if var.lower() in self.available_variables:
                normalized.append(self.available_variables[var.lower()])
            elif var in self.available_variables.values():
                normalized.append(var)
            else:
                logger.warning(f"Unknown variable: {var}. Available: {list(self.available_variables.keys())}")
                continue
        return normalized
    
    def _fetch_urma_data(self, timestamp: datetime, variables: List[str] = None, progress_bar=None) -> Tuple[Optional[xr.Dataset], Optional[str], Optional[str]]:
        """
        Fetch URMA data for a specific timestamp via Herbie.
        
        URMA data is typically available at 00Z, 06Z, 12Z, 18Z, so we round
        to the nearest available hour.
        
        Args:
            timestamp: Datetime for which to fetch data
            variables: List of variables to download (if None, downloads all available)
            
        Returns:
            Tuple of (xarray Dataset or None, found message, error message)
        """
        try:
            # Round timestamp to the nearest hour (URMA data is available hourly)
            # Round to the nearest hour to ensure we're requesting exact hours
            timestamp = timestamp.replace(minute=0, second=0, microsecond=0)
            
            # Format timestamp for Herbie (include specific hour)
            date_str = timestamp.strftime("%Y-%m-%d %H:%M")
            try:
                # Capture Herbie's output to collect messages separately
                with capture_herbie_messages() as (stdout_capture, stderr_capture):
                    H = Herbie(
                        date=date_str,
                        model=self.model,
                        product=self.product,
                        fxx=self.fxx
                    )
                    
                    # If specific variables requested, try to download them
                    if variables:
                        # Normalize variable names to Herbie format
                        herbie_vars = self._normalize_variables(variables)
                        
                        # Try to download each variable
                        datasets = []
                        for var in herbie_vars:
                            try:
                                result = H.xarray(var, verbose=False)
                                if isinstance(result, list):
                                    datasets.extend(result)
                                else:
                                    datasets.append(result)
                            except Exception as e:
                                continue
                        
                        if not datasets:
                            return None, None, None
                        
                        # Drop conflicting scalar coordinates (e.g. heightAboveGround)
                        # before merging, since variables at different levels (2m temp
                        # vs 10m wind) have different values for these coords.
                        conflicting_coords = ['heightAboveGround', 'step', 'time', 'valid_time']
                        cleaned_datasets = []
                        for d in datasets:
                            drop_coords = [c for c in conflicting_coords if c in d.coords and d[c].ndim == 0]
                            cleaned_datasets.append(d.drop_vars(drop_coords) if drop_coords else d)

                        # Merge all datasets
                        if len(cleaned_datasets) == 1:
                            ds = cleaned_datasets[0]
                        else:
                            ds = xr.merge(cleaned_datasets)
                    else:
                        # Download all available variables
                        result = H.xarray(verbose=False)
                        
                        # Handle case where Herbie returns a list of datasets
                        if isinstance(result, list):
                            if len(result) == 0:
                                return None, None, None
                            ds = result[0]  # Take the first dataset
                        else:
                            ds = result
                
                # Ensure we have a valid dataset
                if not isinstance(ds, xr.Dataset):
                    return None, None, None
                
                # Clean dataset attributes to avoid serialization issues
                # Convert PosixPath objects to strings and remove problematic attributes
                clean_ds = ds.copy()
                for attr_name, attr_value in list(clean_ds.attrs.items()):
                    if hasattr(attr_value, '__fspath__'):  # PosixPath objects
                        clean_ds.attrs[attr_name] = str(attr_value)
                    elif not isinstance(attr_value, (str, int, float, bool, list, tuple, np.ndarray, np.number)):
                        # Remove non-serializable attributes
                        del clean_ds.attrs[attr_name]
                
                # Clean variable attributes as well
                for var_name in clean_ds.data_vars:
                    for attr_name, attr_value in list(clean_ds[var_name].attrs.items()):
                        if hasattr(attr_value, '__fspath__'):  # PosixPath objects
                            clean_ds[var_name].attrs[attr_name] = str(attr_value)
                        elif not isinstance(attr_value, (str, int, float, bool, list, tuple, np.ndarray, np.number)):
                            # Remove non-serializable attributes
                            del clean_ds[var_name].attrs[attr_name]
                
                # Get captured messages
                found_message = stdout_capture.getvalue().strip()
                error_message = stderr_capture.getvalue().strip()
                
                return clean_ds, found_message if found_message else None, error_message if error_message else None
                
            except Exception as e:
                # Get captured messages even if there was an error
                found_message = stdout_capture.getvalue().strip()
                error_message = stderr_capture.getvalue().strip()
                if not error_message:
                    error_message = str(e)
                return None, found_message if found_message else None, error_message
                
        except Exception as e:
            return None, None, str(e)
    
    def fetch_urma_via_kerchunk(
        self,
        timestamp: datetime,
        variables: List[str] = None,
        bbox: Tuple[float, float, float, float] = None,
    ) -> Tuple[Optional[xr.Dataset], Optional[str], Optional[str]]:
        """
        Fetch URMA data using Kerchunk reference (lazy S3 access).

        This is an alternative to _fetch_urma_data() that uses pre-built
        Kerchunk references instead of Herbie downloads.

        Args:
            timestamp: Datetime for which to fetch data.
            variables: List of variable names to select.
            bbox: Optional (lon_min, lat_min, lon_max, lat_max) to spatially subset.

        Returns:
            Tuple of (xarray Dataset or None, info message, error message)
        """
        try:
            timestamp = timestamp.replace(minute=0, second=0, microsecond=0)

            store = get_kerchunk_store()

            if bbox:
                ds = store.open_dataset_spatial_subset(timestamp, bbox, variables)
            else:
                ds = store.open_dataset(timestamp, variables)

            if ds is None:
                return None, None, f"No Kerchunk reference for {timestamp}"

            return ds, f"Kerchunk: loaded {timestamp}", None

        except Exception as e:
            return None, None, f"Kerchunk error for {timestamp}: {e}"

    def _calculate_regional_stats(self,
                                 ds: xr.Dataset,
                                 region_data: Dict[str, Any],
                                 variables: List[str]) -> Dict[str, Dict[str, Any]]:
        """
        Calculate regional statistics for specified variables.

        Args:
            ds: URMA xarray Dataset
            region_data: Region information from RegionManager
            variables: List of variables to process

        Returns:
            Dictionary with statistics for each variable
        """
        try:
            import geopandas as gpd
            from shapely.geometry import shape

            region_id = region_data.get('id', 'unknown')
            region_name = region_data.get('name', region_id)
            region_type = region_data.get('type', 'unknown')

            # Create spatial mask using the regionmask approach
            mask_cache_key = f"{region_id}_{ds.dims['y']}_{ds.dims['x']}"

            if hasattr(self, '_mask_cache') and mask_cache_key in self._mask_cache:
                mask = self._mask_cache[mask_cache_key]
            else:
                # Get geometry from region_data and create a GeoDataFrame
                geometry = region_data.get('geometry')
                if geometry is None:
                    raise ValueError(f"No geometry found for region {region_id}")

                # Convert GeoJSON geometry to Shapely geometry
                if isinstance(geometry, dict):
                    shapely_geom = shape(geometry)
                else:
                    shapely_geom = geometry

                # Create GeoDataFrame with the geometry
                region_gdf = gpd.GeoDataFrame(
                    {'name': [region_name], 'id': [region_id]},
                    geometry=[shapely_geom],
                    crs="EPSG:4326"
                )

                logger.debug(f"Created GeoDataFrame for {region_name} ({region_type}), bounds: {shapely_geom.bounds}")

                mask = self.spatial_analyzer.create_spatial_mask_from_gdf(ds, region_gdf)

                # Cache the mask for future use
                if not hasattr(self, '_mask_cache'):
                    self._mask_cache = {}
                self._mask_cache[mask_cache_key] = mask

            # regionmask returns region indices (0, 1, 2...) for points inside, NaN for outside
            # For a single-region GeoDataFrame, the index is 0
            # Check for non-NaN values to find all points inside the region
            inside_mask = ~np.isnan(mask.values)
            logger.debug(f"Spatial mask for {region_name}: {inside_mask.sum()} grid points inside region")

            results = {}
            
            for var_herbie in variables:
                # Find the corresponding variable in the dataset
                var_name = None
                
                # First, try exact match
                if var_herbie in ds.data_vars:
                    var_name = var_herbie
                else:
                    # Try partial matching
                    for ds_var in ds.data_vars:
                        if var_herbie in ds_var or ds_var in var_herbie:
                            var_name = ds_var
                            break
                
                # If still not found, try mapping from Herbie format to dataset format
                if var_name is None:
                    herbie_to_dataset_map = {
                        'TMP:2 m': 't2m',
                        'DPT:2 m': 'd2m',
                        'SPFH:2 m': 'sh2',
                        'UGRD:10 m': 'u10',
                        'VGRD:10 m': 'v10',
                        'WIND:10 m': 'si10',
                        'WDIR:10 m': 'wdir10',
                        'GUST:10 m': 'i10fg',
                        'PRES:surface': 'sp',
                        'VIS:surface': 'vis',
                        'CEIL:cloud': 'ceil',
                        'TCDC:entire': 'tcc',
                        'HTSGW:surface': 'swh',
                        'HGT:surface': 'orog',
                    }
                    if var_herbie in herbie_to_dataset_map:
                        mapped_name = herbie_to_dataset_map[var_herbie]
                        if mapped_name in ds.data_vars:
                            var_name = mapped_name
                
                if var_name is None:
                    logger.warning(f"Variable {var_herbie} not found in dataset. Available: {list(ds.data_vars.keys())}")
                    continue
                
                var_data = ds[var_name]
                
                # Apply spatial mask and get valid values
                # regionmask returns region index (0) for points inside, NaN for outside
                # Use ~isnan to find points inside the region
                masked_data = var_data.where(~np.isnan(mask))
                valid_values = masked_data.values[~np.isnan(masked_data.values)]

                total_inside_region = int(inside_mask.sum())

                if len(valid_values) == 0:
                    logger.warning(f"No valid data points for {var_name} (region has {total_inside_region} grid points)")
                    results[var_name] = {
                        'mean': np.nan,
                        'median': np.nan,
                        'variance': np.nan,
                        'units': var_data.attrs.get('units', ''),
                        'valid_points': 0,
                        'total_points': total_inside_region,
                        'coverage_percentage': 0.0
                    }
                    continue

                # Calculate statistics using optimized numpy functions
                coverage_pct = float(len(valid_values) / total_inside_region * 100) if total_inside_region > 0 else 0.0
                logger.debug(f"Variable {var_name}: {len(valid_values)} valid points, mean={np.mean(valid_values):.2f}")
                stats = {
                    'mean': float(np.mean(valid_values)),
                    'median': float(np.median(valid_values)),
                    'variance': float(np.var(valid_values, ddof=0)),  # Population variance
                    'units': var_data.attrs.get('units', ''),
                    'valid_points': len(valid_values),
                    'total_points': total_inside_region,
                    'coverage_percentage': coverage_pct
                }
                
                results[var_name] = stats
            
            return results
            
        except Exception as e:
            logger.error(f"Error calculating regional statistics: {e}")
            raise
    
    def _geojson_to_shapely(self, geojson_geom: Dict[str, Any]):
        """Convert GeoJSON geometry to Shapely geometry."""
        from shapely.geometry import Polygon, MultiPolygon
        
        geom_type = geojson_geom.get('type', '').lower()
        coordinates = geojson_geom.get('coordinates', [])
        
        if geom_type == 'polygon':
            return Polygon(coordinates[0])
        elif geom_type == 'multipolygon':
            polygons = [Polygon(poly[0]) for poly in coordinates]
            return MultiPolygon(polygons)
        elif geom_type == 'featurecollection':
            # Handle FeatureCollection by extracting geometries from features
            features = geojson_geom.get('features', [])
            if not features:
                raise ValueError("FeatureCollection has no features")
            
            geometries = []
            for feature in features:
                feature_geom = feature.get('geometry', {})
                if feature_geom:
                    # Recursively convert the feature geometry
                    shapely_geom = self._geojson_to_shapely(feature_geom)
                    if hasattr(shapely_geom, 'geoms'):  # MultiPolygon
                        geometries.extend(list(shapely_geom.geoms))
                    else:  # Single Polygon
                        geometries.append(shapely_geom)
            
            if len(geometries) == 1:
                return geometries[0]
            else:
                return MultiPolygon(geometries)
        else:
            raise ValueError(f"Unsupported geometry type: {geom_type}")
    
    
    def get_available_regions(self) -> List[Dict[str, Any]]:
        """Get list of available regions."""
        return self.region_manager.get_all_regions()
    
    def get_available_variables(self) -> Dict[str, str]:
        """Get list of available variables."""
        return self.available_variables.copy()
    
    def get_region_info(self, region_id: str) -> Optional[Dict[str, Any]]:
        """Get information about a specific region."""
        return self.region_manager.get_region_by_id(region_id)
    
    def find_region_by_name(self, city_name: str) -> Optional[Dict[str, Any]]:
        """Find a region by city name (case-insensitive)."""
        regions = self.region_manager.get_all_regions()
        for region in regions:
            if region['name'].lower() == city_name.lower():
                return region
        return None
    
    def check_urma_availability(self, start_date: Union[str, datetime], 
                               end_date: Union[str, datetime]) -> Dict[str, Any]:
        """
        Check what URMA data is available for a date range.
        
        Note: This method now only provides timestamp rounding information
        since we no longer cache data locally.
        
        Args:
            start_date: Start date for checking
            end_date: End date for checking
            
        Returns:
            Dictionary with timestamp rounding information
        """
        try:
            # Parse dates
            if isinstance(start_date, str):
                start_date = pd.to_datetime(start_date)
            if isinstance(end_date, str):
                end_date = pd.to_datetime(end_date)
            
            # Generate hourly timestamps
            timestamps = pd.date_range(start=start_date, end=end_date, freq='1H')
            
            availability = {
                'total_timestamps': len(timestamps),
                'rounded_timestamps': [],
                'unique_rounded_timestamps': [],
                'summary': {}
            }
            
            for timestamp in timestamps:
                # Round to nearest synoptic hour (00Z, 06Z, 12Z, 18Z)
                hour = timestamp.hour
                synoptic_hours = [0, 6, 12, 18]
                nearest_hour = min(synoptic_hours, key=lambda x: abs(x - hour))
                
                if hour >= 21:
                    rounded_timestamp = timestamp.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
                else:
                    rounded_timestamp = timestamp.replace(hour=nearest_hour, minute=0, second=0, microsecond=0)
                
                availability['rounded_timestamps'].append(rounded_timestamp)
            
            # Calculate summary
            unique_rounded = list(set(availability['rounded_timestamps']))
            availability['unique_rounded_timestamps'] = unique_rounded
            availability['summary'] = {
                'total_timestamps': len(timestamps),
                'unique_rounded_timestamps': len(unique_rounded),
                'reduction_factor': len(timestamps) / len(unique_rounded) if unique_rounded else 0
            }
            
            return availability
            
        except Exception as e:
            logger.error(f"Error checking URMA availability: {e}")
            return {'error': str(e)}


def get_urma_query_engine(config_path: str = "data_config.yaml") -> URMAQueryEngine:
    """Get a URMA query engine instance."""
    return URMAQueryEngine(config_path=config_path)
