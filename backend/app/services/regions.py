"""
Geospatial region utilities for managing different types of regions
important for trading, insurance, and weather analysis.

This module provides utilities for:
- Major metropolitan regions (loaded from GCS)
- Trading hubs (power, gas, commodities)
- Shipping lanes and ports
- Insurance regions
- Custom region definitions
- Visualization utilities
"""

import json
import os
import tempfile
import yaml
from typing import Dict, List, Optional, Tuple, Union, Any
from datetime import datetime
import numpy as np
import pandas as pd
from shapely.geometry import Point, Polygon, MultiPolygon
from shapely.ops import unary_union
import geopandas as gpd
from loguru import logger
from .gcp_utils import get_gcs_utils, check_gcp_authentication
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import Polygon as MPLPolygon
import plotly.graph_objects as go
import plotly.express as px

# Import OSMnx for downloading real boundaries
try:
    import osmnx as ox
    OSMNX_AVAILABLE = True
except ImportError:
    OSMNX_AVAILABLE = False
    logger.warning("OSMnx not available - download functionality will be limited")


def load_data_config(config_path: str = "data_config.yaml") -> Dict[str, Any]:
    """
    Load data configuration from YAML file.
    
    Args:
        config_path: Path to the configuration file
        
    Returns:
        Dictionary containing configuration data
    """
    # Try multiple possible locations for the config file
    possible_paths = [
        config_path,
        f"../{config_path}",
        f"../../{config_path}",
        os.path.join(os.path.dirname(__file__), "..", "..", config_path)
    ]
    
    for path in possible_paths:
        try:
            if os.path.exists(path):
                with open(path, 'r') as file:
                    config = yaml.safe_load(file)
                logger.info(f"Loaded configuration from {path}")
                return config
        except Exception as e:
            logger.debug(f"Failed to load config from {path}: {e}")
            continue
    
    logger.error(f"Could not find configuration file in any of these locations: {possible_paths}")
    return {}


class RegionDownloader:
    """Utility class for downloading and uploading region data to GCS."""
    
    def __init__(self, config_path: str = "data_config.yaml"):
        self.config = load_data_config(config_path)
        if not self.config:
            raise ValueError("Could not load configuration file")
        
        self.gcs_project = self.config.get('gcs-project')
        self.regions_bucket = self.config.get('gcs-buckets', {}).get('regions')
        
        if not self.gcs_project or not self.regions_bucket:
            raise ValueError("Missing GCS configuration")
        
        # Use new GCP utilities
        self.gcs_utils = get_gcs_utils(project_id=self.gcs_project, config_path=config_path)
        
        # Check authentication
        if not self.gcs_utils.check_authentication():
            logger.warning("GCP authentication failed. Please run: gcloud auth application-default login")
    
    def download_metropolitan_regions(self) -> bool:
        """
        Download metropolitan regions from OSMnx and upload to GCS.
        
        Returns:
            True if successful, False otherwise
        """
        if not OSMNX_AVAILABLE:
            logger.error("OSMnx not available - cannot download metropolitan regions")
            return False
        
        try:
            logger.info("Starting metropolitan regions download...")
            
            # Get configuration
            metropolitan_config = self.config.get('metropolitan_regions', {})
            region_names = metropolitan_config.get('names', [])
            gcs_file_path = metropolitan_config.get('gcs-path')
            
            if not region_names or not gcs_file_path:
                logger.error("Missing metropolitan regions configuration")
                return False
            
            # Download regions using OSMnx
            all_regions = []
            for region_name in region_names:
                logger.info(f"Downloading boundary for: {region_name}")
                try:
                    gdf = ox.geocode_to_gdf(region_name)
                    all_regions.append(gdf)
                except Exception as e:
                    logger.warning(f"Failed to download {region_name}: {e}")
                    continue
            
            if not all_regions:
                logger.error("No regions were successfully downloaded")
                return False
            
            # Combine all regions
            combined_gdf = gpd.GeoDataFrame(pd.concat(all_regions, ignore_index=True))
            
            # Upload to GCS
            success = self._upload_to_gcs(combined_gdf, gcs_file_path)
            
            if success:
                logger.info(f"Successfully uploaded {len(combined_gdf)} metropolitan regions to GCS")
            else:
                logger.error("Failed to upload metropolitan regions to GCS")
            
            return success
            
        except Exception as e:
            logger.error(f"Error downloading metropolitan regions: {e}")
            return False
    
    def download_port_regions(self) -> bool:
        """
        Download port regions from OSMnx and upload to GCS.
        
        Returns:
            True if successful, False otherwise
        """
        if not OSMNX_AVAILABLE:
            logger.error("OSMnx not available - cannot download port regions")
            return False
        
        try:
            logger.info("Starting port regions download...")
            
            # Get configuration
            ports_config = self.config.get('ports', {})
            ports = ports_config.get('names', [])
            gcs_file_path = ports_config.get('gcs-path')
            
            if not ports:
                logger.warning("No ports configured for download")
                return False
            
            if not gcs_file_path:
                logger.error("Missing GCS path for ports")
                return False
            
            # Download port regions using OSMnx
            all_ports = []
            for port_name in ports:
                logger.info(f"Downloading boundary for port: {port_name}")
                try:
                    # Try different search strategies for ports
                    gdf = None
                    
                    # First try: search for the port name directly
                    try:
                        gdf = ox.geocode_to_gdf(port_name)
                    except:
                        pass
                    
                    # Second try: search for "Port of [city]" if it contains "Port of"
                    if gdf is None and "Port of" in port_name:
                        city_name = port_name.replace("Port of", "").strip()
                        try:
                            gdf = ox.geocode_to_gdf(city_name)
                        except:
                            pass
                    
                    # Third try: search for just the city name
                    if gdf is None:
                        # Extract city name from port name
                        city_name = port_name.replace("Port of", "").replace("Port", "").strip()
                        if " and " in city_name:
                            city_name = city_name.split(" and ")[0].strip()
                        try:
                            gdf = ox.geocode_to_gdf(city_name)
                        except:
                            pass
                    
                    if gdf is not None:
                        # Add port-specific metadata
                        gdf['port_name'] = port_name
                        gdf['region_type'] = 'port'
                        all_ports.append(gdf)
                        logger.info(f"Successfully downloaded boundary for: {port_name}")
                    else:
                        logger.warning(f"Could not find boundary for port: {port_name}")
                        
                except Exception as e:
                    logger.warning(f"Failed to download {port_name}: {e}")
                    continue
            
            if not all_ports:
                logger.error("No port regions were successfully downloaded")
                return False
            
            # Combine all port regions
            combined_gdf = gpd.GeoDataFrame(pd.concat(all_ports, ignore_index=True))
            
            # Upload to GCS using configured path
            success = self._upload_to_gcs(combined_gdf, gcs_file_path)
            
            if success:
                logger.info(f"Successfully uploaded {len(combined_gdf)} port regions to GCS")
            else:
                logger.error("Failed to upload port regions to GCS")
            
            return success
            
        except Exception as e:  
            logger.error(f"Error downloading port regions: {e}")
            return False
    
    def download_all_regions(self) -> Dict[str, bool]:
        """
        Download all configured region types.
        
        Returns:
            Dictionary with download results for each region type
        """
        results = {}
        
        # Download metropolitan regions
        results['metropolitan'] = self.download_metropolitan_regions()
        
        # Download port regions
        results['ports'] = self.download_port_regions()
        
        return results
    
    def _upload_to_gcs(self, gdf: gpd.GeoDataFrame, gcs_file_path: str) -> bool:
        """
        Upload a GeoDataFrame to GCS as a shapefile.
        
        Args:
            gdf: GeoDataFrame to upload
            gcs_file_path: Path in GCS bucket (e.g., 'regions/regions.shp')
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Construct full GCS path
            full_gcs_path = f"gs://{self.regions_bucket}/{gcs_file_path}"
            
            # Use new GCP utilities for upload
            success = self.gcs_utils.write_gcs_file(gdf, full_gcs_path, file_type='geopandas')
            
            if success:
                logger.info(f"Successfully uploaded to {full_gcs_path}")
            else:
                logger.error(f"Failed to upload to {full_gcs_path}")
            
            return success
                
        except Exception as e:
            logger.error(f"Error uploading to GCS: {e}")
            return False


class RegionManager:
    """Manages geospatial regions for weather data analysis."""
    
    def __init__(self, config_path: str = "data_config.yaml"):
        self.config = load_data_config(config_path)
        
        # Initialize GCS utilities
        self.gcs_utils = get_gcs_utils(config_path=config_path)
        
        # Check authentication
        if not self.gcs_utils.check_authentication():
            logger.warning("GCP authentication failed. Some region data may not be available.")
        
        self.regions_data = {}
        self.metropolitan_gdf = None
        self.rto_gdf = None
        self.ports_gdf = None
        self.synmax_sub_regions_gdf = None
        self.region_types = {
            'metropolitan': 'Major metropolitan areas',
            'trading_hub': 'Power trading hubs',
            'port': 'Major ports and shipping facilities',
            'synmax_sub_region': 'SynMax sub-regions',
            'custom': 'User-defined custom regions'
        }
        self._load_regions()
    
    def _load_regions(self):
        """Load all region data from GCS and other sources."""
        try:
            # Load metropolitan regions from GCS
            self._load_metropolitan_regions_from_gcs()

            # Load other region types
            self._load_trading_hub_regions()
            self._load_port_regions()

            # Load SynMax sub-regions (production basins, state regions)
            self._load_synmax_sub_regions_from_gcs()

            logger.info(f"Loaded {len(self.regions_data)} region definitions")

        except Exception as e:
            logger.error(f"Error loading region definitions: {e}")
            self.regions_data = {}
    
    def _load_metropolitan_regions_from_gcs(self):
        """Load metropolitan regions from GCS shapefile."""
        try:
            if not self.config:
                logger.warning("No configuration loaded, skipping metropolitan regions")
                return
            
            # Get GCS configuration
            gcs_project = self.config.get('gcs-project')
            regions_bucket = self.config.get('gcs-buckets', {}).get('regions')
            metropolitan_config = self.config.get('metropolitan_regions', {})
            gcs_path = metropolitan_config.get('gcs-path')
            
            if not all([gcs_project, regions_bucket, gcs_path]):
                logger.warning("Missing GCS configuration for metropolitan regions")
                return
            
            # Construct full GCS path
            full_gcs_path = f"gs://{regions_bucket}/{gcs_path}"
            
            # Load from GCS using new utilities
            self.metropolitan_gdf = self.gcs_utils.read_gcs_file(full_gcs_path, file_type='geopandas')
            
            # Get city names from config to map to GCS data
            metropolitan_regions = self.config.get('metropolitan_regions', {}).get('names', [])
            
            # Convert to region data format
            for idx, row in self.metropolitan_gdf.iterrows():
                region_id = f"metro_{idx}"
                
                # Use city name from config if available, otherwise try various column names
                city_name = None
                if idx < len(metropolitan_regions):
                    city_name = metropolitan_regions[idx]
                else:
                    # Try different possible column names for city name
                    for col_name in ['display_name', 'name', 'NAME', 'city', 'CITY', 'place_name']:
                        if col_name in row and pd.notna(row[col_name]):
                            city_name = row[col_name]
                            break
                
                # Fallback to generic name if no city name found
                if not city_name:
                    city_name = f'Metropolitan Region {idx}'
                
                region_data = {
                    'id': region_id,
                    'name': city_name,
                    'type': 'metropolitan',
                    'country': 'US',
                    'geometry': row.geometry.__geo_interface__ if hasattr(row.geometry, '__geo_interface__') else None,
                    'metadata': {
                        'population': row.get('population', 0),
                        'area_km2': row.get('area_km2', 0),
                        'source': 'OSMnx via GCS',
                        'gcs_loaded': True
                    }
                }
                self.regions_data[region_id] = region_data
            
            logger.info(f"Loaded {len(self.metropolitan_gdf)} metropolitan regions from GCS")
            
        except Exception as e:
            logger.error(f"Error loading metropolitan regions from GCS: {e}")
            logger.warning("Falling back to basic metropolitan region definitions")
            self._load_basic_metropolitan_regions()
            self.metropolitan_gdf = None
    
    def _load_basic_metropolitan_regions(self):
        """Load basic metropolitan region definitions from config when GCS is not available."""
        metropolitan_regions = self.config.get('metropolitan_regions', {}).get('names', [])
        
        for idx, city in enumerate(metropolitan_regions):
            region_id = f"metro_{idx}"
            region_data = {
                'id': region_id,
                'name': city,
                'type': 'metropolitan',
                'country': 'US',
                'geometry': None,  # No geometry available without GCS
                'metadata': {
                    'population': 0,
                    'area_km2': 0,
                    'source': 'Config only (GCS unavailable)',
                    'gcs_loaded': False
                }
            }
            self.regions_data[region_id] = region_data
    
    def _load_trading_hub_regions(self):
        """Load power trading hub region definitions from GCS."""
        try:
            if not self.config:
                logger.warning("No configuration loaded, skipping trading hub regions")
                return
            
            # Get GCS configuration
            gcs_project = self.config.get('gcs-project')
            regions_bucket = self.config.get('gcs-buckets', {}).get('regions')
            trading_hub_config = self.config.get('power_trading_hubs', {})
            gcs_path = trading_hub_config.get('gcs-path')
            
            if not all([gcs_project, regions_bucket, gcs_path]):
                logger.warning("Missing GCS configuration for power trading hubs")
                # Fallback to basic trading hub definitions
                self._load_basic_trading_hub_regions()
                return
            
            # Construct full GCS path
            full_gcs_path = f"gs://{regions_bucket}/{gcs_path}"
            
            # Load from GCS using new utilities
            self.rto_gdf = self.gcs_utils.read_gcs_file(full_gcs_path, file_type='geopandas')
            
            # Convert to region data format
            for idx, row in self.rto_gdf.iterrows():
                # Extract RTO name from the data (try multiple possible column names)
                rto_name = (row.get('RTO_ISO') or 
                           row.get('LOC_ABBREV') or 
                           row.get('NAME') or 
                           row.get('LOC_NAME') or 
                           f'RTO_{idx}')
                hub_id = f"hub_{rto_name.lower().replace(' ', '_').replace('-', '_')}"
                region_data = {
                    'id': hub_id,
                    'name': rto_name,
                    'type': 'trading_hub',
                    'country': 'US',
                    'geometry': row.geometry.__geo_interface__ if hasattr(row.geometry, '__geo_interface__') else None,
                    'metadata': {
                        'hub_type': 'power',
                        'description': f'{rto_name} power trading hub',
                        'source': 'RTO Regions via GCS',
                        'gcs_loaded': True
                    }
                }
                self.regions_data[hub_id] = region_data
            
            logger.info(f"Loaded {len(self.rto_gdf)} power trading hub regions from GCS")
            
        except Exception as e:
            logger.error(f"Error loading power trading hub regions from GCS: {e}")
            logger.warning("Falling back to basic trading hub definitions")
            # Fallback to basic trading hub definitions
            self._load_basic_trading_hub_regions()
    
    def _load_basic_trading_hub_regions(self):
        """Load basic power trading hub region definitions from config."""
        power_trading_hubs = self.config.get('power_trading_hubs', {}).get('names', [])
        
        for hub in power_trading_hubs:
            hub_id = f"hub_{hub.lower().replace(' ', '_').replace('-', '_')}"
            region_data = {
                'id': hub_id,
                'name': hub,
                'type': 'trading_hub',
                'country': 'US',
                'geometry': None,  # Trading hubs are point locations
                'metadata': {
                    'hub_type': 'power',
                    'description': f'{hub} power trading hub',
                    'source': 'Config only'
                }
            }
            self.regions_data[hub_id] = region_data
    
    def _load_port_regions(self):
        """Load port region definitions from GCS."""
        try:
            if not self.config:
                logger.warning("No configuration loaded, skipping port regions")
                return
            
            # Get GCS configuration
            gcs_project = self.config.get('gcs-project')
            regions_bucket = self.config.get('gcs-buckets', {}).get('regions')
            ports_config = self.config.get('ports', {})
            gcs_path = ports_config.get('gcs-path')
            
            if not all([gcs_project, regions_bucket, gcs_path]):
                logger.warning("Missing GCS configuration for ports")
                # Fallback to basic port definitions
                self._load_basic_port_regions()
                return
            
            # Construct full GCS path
            full_gcs_path = f"gs://{regions_bucket}/{gcs_path}"
            
            # Load from GCS using new utilities
            self.ports_gdf = self.gcs_utils.read_gcs_file(full_gcs_path, file_type='geopandas')
            
            # Convert to region data format
            for idx, row in self.ports_gdf.iterrows():
                # Extract port name from the data (try multiple possible column names)
                port_name = (row.get('port_name') or 
                           row.get('name') or 
                           row.get('NAME') or 
                           row.get('PORT_NAME') or 
                           f'Port_{idx}')
                port_id = f"port_{port_name.lower().replace(' ', '_').replace('-', '_')}"
                region_data = {
                    'id': port_id,
                    'name': port_name,
                    'type': 'port',
                    'country': 'US',
                    'geometry': row.geometry.__geo_interface__ if hasattr(row.geometry, '__geo_interface__') else None,
                    'metadata': {
                        'port_type': 'shipping',
                        'description': f'{port_name} port facility',
                        'source': 'Ports via GCS',
                        'gcs_loaded': True
                    }
                }
                self.regions_data[port_id] = region_data
            
            logger.info(f"Loaded {len(self.ports_gdf)} port regions from GCS")
            
        except Exception as e:
            logger.error(f"Error loading port regions from GCS: {e}")
            logger.warning("Falling back to basic port definitions")
            # Fallback to basic port definitions
            self._load_basic_port_regions()
    
    def _load_basic_port_regions(self):
        """Load basic port region definitions from config."""
        ports_config = self.config.get('ports', {})
        ports = ports_config.get('names', [])

        for port in ports:
            port_id = f"port_{port.lower().replace(' ', '_').replace('-', '_')}"
            region_data = {
                'id': port_id,
                'name': port,
                'type': 'port',
                'country': 'US',
                'geometry': None,  # Ports are point/polygon features
                'metadata': {
                    'port_type': 'shipping',
                    'description': f'{port} port facility',
                    'source': 'Config only'
                }
            }
            self.regions_data[port_id] = region_data

    def _load_synmax_sub_regions_from_gcs(self):
        """Load SynMax sub-regions (production basins, state regions) from GCS.

        These are stored as individual shapefiles in a GCS folder, one per region.
        Schema: SUB_REGION (name), STATEFP, STATE_NAME, STATE_AB, geometry
        """
        try:
            if not self.config:
                logger.warning("No configuration loaded, skipping SynMax sub-regions")
                return

            # Get GCS configuration
            regions_bucket = self.config.get('gcs-buckets', {}).get('regions')
            synmax_config = self.config.get('synmax_sub_regions', {})
            gcs_folder = synmax_config.get('gcs-folder')

            if not all([regions_bucket, gcs_folder]):
                logger.warning("Missing GCS configuration for SynMax sub-regions")
                return

            # List all shapefiles in the folder
            from google.cloud import storage
            client = storage.Client()
            bucket = client.bucket(regions_bucket)

            # Find all .shp files in the folder
            prefix = f"{gcs_folder}/"
            blobs = list(bucket.list_blobs(prefix=prefix))
            shp_files = [b.name for b in blobs if b.name.endswith('.shp')]

            if not shp_files:
                logger.warning(f"No shapefiles found in gs://{regions_bucket}/{gcs_folder}")
                return

            logger.info(f"Found {len(shp_files)} SynMax sub-region shapefiles")

            # Load each shapefile and combine
            all_regions = []
            for shp_path in shp_files:
                try:
                    full_gcs_path = f"gs://{regions_bucket}/{shp_path}"
                    gdf = self.gcs_utils.read_gcs_file(full_gcs_path, file_type='geopandas')

                    if gdf is not None and not gdf.empty:
                        all_regions.append(gdf)
                except Exception as e:
                    logger.warning(f"Failed to load {shp_path}: {e}")
                    continue

            if not all_regions:
                logger.warning("No SynMax sub-regions were successfully loaded")
                return

            # Combine all regions into a single GeoDataFrame
            self.synmax_sub_regions_gdf = gpd.GeoDataFrame(
                pd.concat(all_regions, ignore_index=True)
            )

            # Ensure consistent CRS
            if self.synmax_sub_regions_gdf.crs is None:
                self.synmax_sub_regions_gdf.crs = 'EPSG:4326'

            # Convert to region data format
            for idx, row in self.synmax_sub_regions_gdf.iterrows():
                # Get region name from SUB_REGION column
                sub_region_name = row.get('SUB_REGION', f'SubRegion_{idx}')
                state_ab = row.get('STATE_AB', '')
                state_name = row.get('STATE_NAME', '')

                # Create a clean ID from the sub-region name
                region_id = f"synmax_{sub_region_name.lower().replace(' ', '_').replace('-', '_').replace('(', '').replace(')', '')}"

                region_data = {
                    'id': region_id,
                    'name': sub_region_name,
                    'type': 'synmax_sub_region',
                    'country': 'US',
                    'geometry': row.geometry.__geo_interface__ if hasattr(row.geometry, '__geo_interface__') else None,
                    'metadata': {
                        'state_abbrev': state_ab,
                        'state_name': state_name,
                        'source': 'SynMax via GCS',
                        'gcs_loaded': True
                    }
                }
                self.regions_data[region_id] = region_data

            logger.info(f"Loaded {len(self.synmax_sub_regions_gdf)} SynMax sub-regions from GCS")

        except Exception as e:
            logger.error(f"Error loading SynMax sub-regions from GCS: {e}")
            self.synmax_sub_regions_gdf = None

    def get_regions_by_type(self, region_type: str) -> List[Dict[str, Any]]:
        """Get all regions of a specific type."""
        return [region for region in self.regions_data.values() if region['type'] == region_type]
    
    def get_all_regions(self) -> List[Dict[str, Any]]:
        """Get all regions."""
        return list(self.regions_data.values())
    
    def get_region_by_id(self, region_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific region by ID."""
        return self.regions_data.get(region_id)
    
    def get_metropolitan_gdf(self) -> Optional[gpd.GeoDataFrame]:
        """Get the metropolitan regions as a GeoDataFrame."""
        return self.metropolitan_gdf
    
    def get_rto_gdf(self) -> Optional[gpd.GeoDataFrame]:
        """Get the RTO regions as a GeoDataFrame."""
        return self.rto_gdf
    
    def get_ports_gdf(self) -> Optional[gpd.GeoDataFrame]:
        """Get the ports regions as a GeoDataFrame."""
        return self.ports_gdf

    def get_synmax_sub_regions_gdf(self) -> Optional[gpd.GeoDataFrame]:
        """Get the SynMax sub-regions as a GeoDataFrame."""
        return self.synmax_sub_regions_gdf

    def get_region(self, region_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific region by ID. Alias for get_region_by_id."""
        return self.get_region_by_id(region_id)

    def get_regions_by_country(self, country: str) -> List[Dict[str, Any]]:
        """Get all regions for a specific country."""
        return [r for r in self.regions_data.values()
                if r.get('country', '').upper() == country.upper()]

    def get_region_bounds(self, region_id: str) -> Optional[Tuple[float, float, float, float]]:
        """Get the bounding box of a region as (min_lon, min_lat, max_lon, max_lat)."""
        region = self.get_region_by_id(region_id)
        if not region or not region.get('geometry'):
            return None

        try:
            from shapely.geometry import shape
            geom = shape(region['geometry'])
            bounds = geom.bounds  # (minx, miny, maxx, maxy)
            return bounds
        except Exception as e:
            logger.error(f"Error calculating bounds for {region_id}: {e}")
            return None

    def get_region_centroid(self, region_id: str) -> Optional[Tuple[float, float]]:
        """Get the centroid of a region as (longitude, latitude)."""
        region = self.get_region_by_id(region_id)
        if not region or not region.get('geometry'):
            return None

        try:
            from shapely.geometry import shape
            geom = shape(region['geometry'])
            centroid = geom.centroid
            return (centroid.x, centroid.y)
        except Exception as e:
            logger.error(f"Error calculating centroid for {region_id}: {e}")
            return None

    def calculate_region_area(self, region_id: str) -> Optional[float]:
        """Calculate the area of a region in square kilometers."""
        region = self.get_region_by_id(region_id)
        if not region or not region.get('geometry'):
            return None

        try:
            from shapely.geometry import shape
            import pyproj
            from shapely.ops import transform

            geom = shape(region['geometry'])

            # Transform to equal-area projection for accurate area calculation
            # Use Albers Equal Area centered on the geometry
            centroid = geom.centroid
            proj_string = f"+proj=aea +lat_1={centroid.y-5} +lat_2={centroid.y+5} +lat_0={centroid.y} +lon_0={centroid.x} +x_0=0 +y_0=0 +datum=WGS84 +units=m +no_defs"

            project = pyproj.Transformer.from_crs(
                "EPSG:4326", proj_string, always_xy=True
            ).transform

            geom_projected = transform(project, geom)
            area_m2 = geom_projected.area
            area_km2 = area_m2 / 1_000_000

            return area_km2
        except Exception as e:
            logger.error(f"Error calculating area for {region_id}: {e}")
            return None

    def point_in_region(self, longitude: float, latitude: float, region_id: str) -> bool:
        """Check if a point is within a region."""
        region = self.get_region_by_id(region_id)
        if not region or not region.get('geometry'):
            return False

        try:
            from shapely.geometry import shape, Point
            geom = shape(region['geometry'])
            point = Point(longitude, latitude)
            return geom.contains(point)
        except Exception as e:
            logger.error(f"Error checking point in region {region_id}: {e}")
            return False

    def get_regions_containing_point(self, longitude: float, latitude: float) -> List[Dict[str, Any]]:
        """Find all regions that contain a given point."""
        from shapely.geometry import shape, Point
        point = Point(longitude, latitude)

        containing = []
        for region in self.regions_data.values():
            if not region.get('geometry'):
                continue
            try:
                geom = shape(region['geometry'])
                if geom.contains(point):
                    containing.append({
                        'id': region['id'],
                        'name': region['name'],
                        'type': region['type'],
                    })
            except Exception:
                continue

        return containing

    def add_custom_region(self, region_id: str, name: str, geometry: Dict[str, Any], 
                         metadata: Dict[str, Any] = None) -> bool:
        """Add a custom region to the manager."""
        try:
            region_data = {
                'id': region_id,
                'name': name,
                'type': 'custom',
                'country': 'US',
                'geometry': geometry,
                'metadata': metadata or {}
            }
            self.regions_data[region_id] = region_data
            logger.info(f"Added custom region: {region_id}")
            return True
        except Exception as e:
            logger.error(f"Error adding custom region {region_id}: {e}")
            return False
    
    def refresh_metropolitan_regions(self):
        """Refresh metropolitan regions from GCS."""
        logger.info("Refreshing metropolitan regions from GCS...")
        self._load_metropolitan_regions_from_gcs()


class RegionVisualizer:
    """Visualization utilities for geospatial regions using Plotly with basemaps."""
    
    def __init__(self, region_manager: RegionManager):
        self.region_manager = region_manager
    
    def plot_single_city(self, city_name: str, zoom: int = 8, height: int = 600) -> go.Figure:
        """
        Plot a single city with OpenStreetMap basemap.
        
        Args:
            city_name: Name of the city to plot
            zoom: Map zoom level
            height: Figure height
            
        Returns:
            Plotly figure object
        """
        metro_gdf = self.region_manager.get_metropolitan_gdf()
        if metro_gdf is None or metro_gdf.empty:
            logger.warning("No metropolitan regions data available")
            return None
        
        city_gdf = metro_gdf[metro_gdf['name'] == city_name]
        
        if city_gdf.empty:
            logger.warning(f"No data found for {city_name}")
            return None

        # Create a plotly figure with OpenStreetMap basemap
        fig = px.choropleth_mapbox(city_gdf,
                                  geojson=city_gdf.geometry.__geo_interface__,
                                  locations=city_gdf.index,
                                  color=city_gdf.index,
                                  mapbox_style="open-street-map",
                                  zoom=zoom,
                                  center={"lat": city_gdf.geometry.centroid.y.iloc[0], 
                                         "lon": city_gdf.geometry.centroid.x.iloc[0]},
                                  opacity=0.6,
                                  title=f"{city_name} Metropolitan Area Boundary")
        
        fig.update_layout(
            showlegend=False,
            margin={"r":0,"t":30,"l":0,"b":0},
            height=height
        )
        
        return fig
    
    def plot_all_cities(self, zoom: int = 4, height: int = 600) -> go.Figure:
        """
        Plot all cities with OpenStreetMap basemap.
        
        Args:
            zoom: Map zoom level
            height: Figure height
            
        Returns:
            Plotly figure object
        """
        metro_gdf = self.region_manager.get_metropolitan_gdf()
        if metro_gdf is None or metro_gdf.empty:
            logger.warning("No metropolitan regions data available")
            return None

        # Create a plotly figure with OpenStreetMap basemap
        fig = px.choropleth_mapbox(metro_gdf,
                                  geojson=metro_gdf.geometry.__geo_interface__,
                                  locations=metro_gdf.index,
                                  color=metro_gdf.index,
                                  mapbox_style="open-street-map",
                                  zoom=zoom,
                                  opacity=0.6,
                                  title="All Metropolitan Areas")
        
        fig.update_layout(
            showlegend=False,
            margin={"r":0,"t":30,"l":0,"b":0},
            height=height
        )
        
        return fig
    
    def plot_single_rto_iso(self, rto_iso: str, zoom: int = 6, height: int = 600) -> go.Figure:
        """
        Plot a single RTO ISO group with OpenStreetMap basemap.
        
        Args:
            rto_iso: RTO ISO code to plot (e.g., 'CAISO', 'ERCOT')
            zoom: Map zoom level
            height: Figure height
            
        Returns:
            Plotly figure object
        """
        rto_gdf = self.region_manager.get_rto_gdf()
        if rto_gdf is None or rto_gdf.empty:
            logger.warning("No RTO regions data available")
            return None
        
        # Filter by RTO_ISO
        rto_filtered = rto_gdf[rto_gdf['RTO_ISO'] == rto_iso]
        
        if rto_filtered.empty:
            logger.warning(f"No data found for RTO ISO {rto_iso}")
            return None

        # Create a plotly figure with OpenStreetMap basemap
        fig = px.choropleth_mapbox(rto_filtered,
                                  geojson=rto_filtered.geometry.__geo_interface__,
                                  locations=rto_filtered.index,
                                  color=rto_filtered.index,
                                  mapbox_style="open-street-map",
                                  zoom=zoom,
                                  center={"lat": rto_filtered.geometry.centroid.y.mean(), 
                                         "lon": rto_filtered.geometry.centroid.x.mean()},
                                  opacity=0.6,
                                  title=f"{rto_iso} RTO Regions")
        
        fig.update_layout(
            showlegend=False,
            margin={"r":0,"t":30,"l":0,"b":0},
            height=height
        )
        
        return fig
    
    def plot_single_rto_region(self, region_name: str, zoom: int = 8, height: int = 600) -> go.Figure:
        """
        Plot a single RTO region with OpenStreetMap basemap.
        
        Args:
            region_name: Name of the RTO region to plot
            zoom: Map zoom level
            height: Figure height
            
        Returns:
            Plotly figure object
        """
        rto_gdf = self.region_manager.get_rto_gdf()
        if rto_gdf is None or rto_gdf.empty:
            logger.warning("No RTO regions data available")
            return None
        
        # Find region by name (try multiple columns)
        rto_filtered = None
        for col in ['LOC_ABBREV', 'NAME', 'LOC_NAME']:
            if col in rto_gdf.columns:
                rto_filtered = rto_gdf[rto_gdf[col] == region_name]
                if not rto_filtered.empty:
                    break
        
        if rto_filtered is None or rto_filtered.empty:
            logger.warning(f"No data found for RTO region {region_name}")
            return None

        # Create a plotly figure with OpenStreetMap basemap
        fig = px.choropleth_mapbox(rto_filtered,
                                  geojson=rto_filtered.geometry.__geo_interface__,
                                  locations=rto_filtered.index,
                                  color=rto_filtered.index,
                                  mapbox_style="open-street-map",
                                  zoom=zoom,
                                  center={"lat": rto_filtered.geometry.centroid.y.iloc[0], 
                                         "lon": rto_filtered.geometry.centroid.x.iloc[0]},
                                  opacity=0.6,
                                  title=f"{region_name} RTO Region")
        
        fig.update_layout(
            showlegend=False,
            margin={"r":0,"t":30,"l":0,"b":0},
            height=height
        )
        
        return fig
    
    def plot_single_port(self, port_name: str, zoom: int = 8, height: int = 600) -> go.Figure:
        """
        Plot a single port with OpenStreetMap basemap.
        
        Args:
            port_name: Name of the port to plot
            zoom: Map zoom level
            height: Figure height
            
        Returns:
            Plotly figure object
        """
        ports_gdf = self.region_manager.get_ports_gdf()
        if ports_gdf is None or ports_gdf.empty:
            logger.warning("No ports data available")
            return None
        
        # Find port by name (try multiple columns)
        port_filtered = None
        for col in ['port_name', 'name', 'NAME', 'PORT_NAME']:
            if col in ports_gdf.columns:
                port_filtered = ports_gdf[ports_gdf[col] == port_name]
                if not port_filtered.empty:
                    break
        
        if port_filtered is None or port_filtered.empty:
            logger.warning(f"No data found for port {port_name}")
            return None

        # Create a plotly figure with OpenStreetMap basemap
        fig = px.choropleth_mapbox(port_filtered,
                                  geojson=port_filtered.geometry.__geo_interface__,
                                  locations=port_filtered.index,
                                  color=port_filtered.index,
                                  mapbox_style="open-street-map",
                                  zoom=zoom,
                                  center={"lat": port_filtered.geometry.centroid.y.iloc[0], 
                                         "lon": port_filtered.geometry.centroid.x.iloc[0]},
                                  opacity=0.6,
                                  title=f"{port_name} Port")
        
        fig.update_layout(
            showlegend=False,
            margin={"r":0,"t":30,"l":0,"b":0},
            height=height
        )
        
        return fig
    
    def plot_all_ports(self, zoom: int = 4, height: int = 600) -> go.Figure:
        """
        Plot all ports with OpenStreetMap basemap.
        
        Args:
            zoom: Map zoom level
            height: Figure height
            
        Returns:
            Plotly figure object
        """
        ports_gdf = self.region_manager.get_ports_gdf()
        if ports_gdf is None or ports_gdf.empty:
            logger.warning("No ports data available")
            return None

        # Create a plotly figure with OpenStreetMap basemap
        fig = px.choropleth_mapbox(ports_gdf,
                                  geojson=ports_gdf.geometry.__geo_interface__,
                                  locations=ports_gdf.index,
                                  color=ports_gdf.index,
                                  mapbox_style="open-street-map",
                                  zoom=zoom,
                                  opacity=0.6,
                                  title="All Ports")
        
        fig.update_layout(
            showlegend=False,
            margin={"r":0,"t":30,"l":0,"b":0},
            height=height
        )
        
        return fig
    
    def plot_all_regions_grouped(self, zoom: int = 4, height: int = 600) -> go.Figure:
        """
        Plot all regions grouped by type (cities, RTO regions, ports) with OpenStreetMap basemap.
        
        Args:
            zoom: Map zoom level
            height: Figure height
            
        Returns:
            Plotly figure object
        """
        # Collect all GeoDataFrames
        all_gdfs = []
        colors = ['lightblue', 'lightcoral', 'lightgreen']
        names = ['Metropolitan Areas', 'RTO Regions', 'Ports']
        
        metro_gdf = self.region_manager.get_metropolitan_gdf()
        if metro_gdf is not None and not metro_gdf.empty:
            metro_gdf = metro_gdf.copy()
            metro_gdf['region_type'] = 'Metropolitan'
            metro_gdf['color_group'] = 0
            all_gdfs.append(metro_gdf)
        
        rto_gdf = self.region_manager.get_rto_gdf()
        if rto_gdf is not None and not rto_gdf.empty:
            rto_gdf = rto_gdf.copy()
            rto_gdf['region_type'] = 'RTO'
            rto_gdf['color_group'] = 1
            all_gdfs.append(rto_gdf)
        
        ports_gdf = self.region_manager.get_ports_gdf()
        if ports_gdf is not None and not ports_gdf.empty:
            ports_gdf = ports_gdf.copy()
            ports_gdf['region_type'] = 'Port'
            ports_gdf['color_group'] = 2
            all_gdfs.append(ports_gdf)
        
        if not all_gdfs:
            logger.warning("No region data available")
            return None
        
        # Ensure all GeoDataFrames have the same CRS before combining
        normalized_gdfs = []
        for gdf in all_gdfs:
            gdf_copy = gdf.copy()
            if gdf_copy.crs is None:
                gdf_copy.crs = 'EPSG:4326'  # WGS84
            gdf_copy = gdf_copy.to_crs('EPSG:4326')  # Convert to WGS84
            normalized_gdfs.append(gdf_copy)
        
        # Combine all GeoDataFrames
        combined_gdf = pd.concat(normalized_gdfs, ignore_index=True)
        
        # Create a plotly figure with OpenStreetMap basemap
        fig = px.choropleth_mapbox(combined_gdf,
                                  geojson=combined_gdf.geometry.__geo_interface__,
                                  locations=combined_gdf.index,
                                  color='color_group',
                                  color_discrete_map={0: 'lightblue', 1: 'lightcoral', 2: 'lightgreen'},
                                  mapbox_style="open-street-map",
                                  zoom=zoom,
                                  opacity=0.6,
                                  title="All Regions by Type")
        
        # Update legend
        fig.update_layout(
            legend=dict(
                title="Region Type"
            ),
            margin={"r":0,"t":30,"l":0,"b":0},
            height=height
        )
        
        return fig


# Global region manager instance
region_manager = RegionManager()


def get_region_manager() -> RegionManager:
    """Get the global region manager instance."""
    return region_manager


def get_region_visualizer() -> RegionVisualizer:
    """Get a region visualizer instance."""
    return RegionVisualizer(region_manager)


def get_region_downloader() -> RegionDownloader:
    """Get a region downloader instance."""
    return RegionDownloader()


def download_all_regions() -> Dict[str, bool]:
    """
    Convenience function to download all regions.
    
    Returns:
        Dictionary with download results for each region type
    """
    downloader = get_region_downloader()
    return downloader.download_all_regions()


def download_metropolitan_regions() -> bool:
    """
    Convenience function to download metropolitan regions.
    
    Returns:
        True if successful, False otherwise
    """
    downloader = get_region_downloader()
    return downloader.download_metropolitan_regions()


def download_port_regions() -> bool:
    """
    Convenience function to download port regions.
    
    Returns:
        True if successful, False otherwise
    """
    downloader = get_region_downloader()
    return downloader.download_port_regions()