"""
OSMnx boundary loader for real city boundaries from OpenStreetMap.

This module uses OSMnx to download actual administrative boundaries
from OpenStreetMap, providing the most accurate city boundaries available.
"""

import osmnx as ox
import geopandas as gpd
from typing import Dict, List, Optional, Tuple, Any
from shapely.geometry import Point, Polygon, MultiPolygon
from loguru import logger


class OSMnxBoundaryLoader:
    """Loader for real city boundaries using OSMnx."""
    
    def __init__(self):
        # Configure OSMnx (newer versions use settings instead of config)
        try:
            ox.settings.use_cache = True
            ox.settings.log_console = False
        except AttributeError:
            # Fallback for older versions
            try:
                ox.config(use_cache=True, log_console=False)
            except AttributeError:
                # If neither works, just continue without configuration
                pass
        
        # Major US cities with their search terms for OSMnx
        self.major_cities = {
            "Houston": {
                "state": "Texas",
                "search_term": "Houston, Texas, USA",
                "coords": (-95.3698, 29.7604),
                "population": 2300000
            },
            "New York City": {
                "state": "New York",
                "search_term": "New York City, New York, USA",
                "coords": (-74.0060, 40.7128),
                "population": 8400000
            },
            "Los Angeles": {
                "state": "California",
                "search_term": "Los Angeles, California, USA",
                "coords": (-118.2437, 34.0522),
                "population": 4000000
            },
            "Chicago": {
                "state": "Illinois",
                "search_term": "Chicago, Illinois, USA",
                "coords": (-87.6298, 41.8781),
                "population": 2700000
            },
            "Phoenix": {
                "state": "Arizona",
                "search_term": "Phoenix, Arizona, USA",
                "coords": (-112.0740, 33.4484),
                "population": 1600000
            },
            "Philadelphia": {
                "state": "Pennsylvania",
                "search_term": "Philadelphia, Pennsylvania, USA",
                "coords": (-75.1652, 39.9526),
                "population": 1600000
            },
            "San Antonio": {
                "state": "Texas",
                "search_term": "San Antonio, Texas, USA",
                "coords": (-98.4936, 29.4241),
                "population": 1500000
            },
            "San Diego": {
                "state": "California",
                "search_term": "San Diego, California, USA",
                "coords": (-117.1611, 32.7157),
                "population": 1400000
            },
            "Dallas": {
                "state": "Texas",
                "search_term": "Dallas, Texas, USA",
                "coords": (-96.7970, 32.7767),
                "population": 1300000
            },
            "San Jose": {
                "state": "California",
                "search_term": "San Jose, California, USA",
                "coords": (-121.8863, 37.3382),
                "population": 1000000
            }
        }
    
    def get_city_boundary(self, city_name: str) -> Optional[Dict[str, Any]]:
        """
        Get real city boundary from OpenStreetMap using OSMnx.
        
        Args:
            city_name: Name of the city
            
        Returns:
            Dictionary with boundary data or None if not found
        """
        try:
            if city_name not in self.major_cities:
                logger.error(f"City {city_name} not in major cities list")
                return None
            
            city_info = self.major_cities[city_name]
            search_term = city_info["search_term"]
            
            logger.info(f"Downloading boundary for {search_term} using OSMnx...")
            
            # Get the city boundary using OSMnx
            # First try to get the administrative boundary
            try:
                # Try to get the city as an administrative area
                gdf = ox.geocode_to_gdf(search_term)
                
                if gdf.empty:
                    logger.warning(f"No administrative boundary found for {search_term}")
                    return None
                
                # Get the first (and usually only) result
                city_row = gdf.iloc[0]
                geometry = city_row.geometry
                
                # Extract metadata
                name = city_row.get('display_name', city_name)
                
            except Exception as e:
                logger.warning(f"Could not get administrative boundary for {search_term}: {e}")
                # Fallback: try to get boundary using coordinates
                coords = city_info["coords"]
                try:
                    # Get boundary using coordinates and a buffer
                    gdf = ox.geocode_to_gdf(f"{coords[1]}, {coords[0]}")
                    if not gdf.empty:
                        geometry = gdf.iloc[0].geometry
                        name = city_name
                    else:
                        logger.error(f"Could not get boundary for {city_name} using coordinates")
                        return None
                except Exception as e2:
                    logger.error(f"Could not get boundary for {city_name} using coordinates: {e2}")
                    return None
            
            # Calculate area in square kilometers
            area_km2 = self._calculate_area_km2(geometry)
            
            # Get centroid
            centroid = geometry.centroid
            centroid_coords = (centroid.x, centroid.y)
            
            # Get bounds
            bounds = geometry.bounds  # (minx, miny, maxx, maxy)
            
            boundary_data = {
                'name': name,
                'state': city_info['state'],
                'geometry': geometry,
                'area_km2': area_km2,
                'bounds': bounds,
                'centroid': centroid_coords,
                'source': 'OpenStreetMap via OSMnx',
                'population': city_info['population'],
                'admin_level': 'city',
                'place_type': 'city',
                'search_term': search_term
            }
            
            logger.info(f"Successfully loaded boundary for {boundary_data['name']}")
            logger.info(f"Area: {boundary_data['area_km2']:.1f} km²")
            logger.info(f"Centroid: ({centroid_coords[0]:.3f}, {centroid_coords[1]:.3f})")
            
            return boundary_data
            
        except Exception as e:
            logger.error(f"Error loading boundary for {city_name}: {e}")
            return None
    
    def get_multiple_city_boundaries(self, city_names: List[str] = None) -> Dict[str, Dict[str, Any]]:
        """
        Get boundaries for multiple cities.
        
        Args:
            city_names: List of city names to load (default: all major cities)
            
        Returns:
            Dictionary mapping city names to boundary data
        """
        if city_names is None:
            city_names = list(self.major_cities.keys())
        
        boundaries = {}
        
        for city_name in city_names:
            logger.info(f"Loading boundary for {city_name}")
            boundary = self.get_city_boundary(city_name)
            if boundary:
                boundaries[city_name] = boundary
            else:
                logger.warning(f"Failed to load boundary for {city_name}")
        
        return boundaries
    
    def _calculate_area_km2(self, geometry) -> float:
        """Calculate area in square kilometers."""
        try:
            # Convert from square degrees to square kilometers
            # This is approximate - for more accuracy, we'd need to use a proper projection
            area_deg2 = geometry.area
            # Rough conversion factor for mid-latitudes
            km2_per_deg2 = 111.32 * 111.32 * 0.8  # Approximate
            return area_deg2 * km2_per_deg2
        except Exception:
            return 0.0
    
    def save_boundaries_to_geojson(self, boundaries: Dict[str, Dict[str, Any]], filename: str):
        """Save boundaries to GeoJSON file."""
        try:
            features = []
            for city_name, boundary_data in boundaries.items():
                # Convert geometry to GeoJSON format
                if hasattr(boundary_data['geometry'], 'geoms'):  # MultiPolygon
                    coords = [[list(polygon.exterior.coords) for polygon in boundary_data['geometry'].geoms]]
                    geom_type = "MultiPolygon"
                else:  # Polygon
                    coords = [list(boundary_data['geometry'].exterior.coords)]
                    geom_type = "Polygon"
                
                feature = {
                    "type": "Feature",
                    "properties": {
                        "name": boundary_data['name'],
                        "state": boundary_data['state'],
                        "area_km2": boundary_data['area_km2'],
                        "population": boundary_data['population'],
                        "source": boundary_data['source'],
                        "admin_level": boundary_data['admin_level']
                    },
                    "geometry": {
                        "type": geom_type,
                        "coordinates": coords
                    }
                }
                features.append(feature)
            
            geojson = {
                "type": "FeatureCollection",
                "features": features
            }
            
            import json
            with open(filename, 'w') as f:
                json.dump(geojson, f, indent=2)
            
            logger.info(f"Saved {len(features)} boundaries to {filename}")
            
        except Exception as e:
            logger.error(f"Error saving boundaries to GeoJSON: {e}")


def load_houston_osmnx_boundary() -> Optional[Dict[str, Any]]:
    """Load Houston city boundary from OpenStreetMap using OSMnx."""
    loader = OSMnxBoundaryLoader()
    return loader.get_city_boundary("Houston")


def load_major_cities_osmnx_boundaries() -> Dict[str, Dict[str, Any]]:
    """Load boundaries for major US cities using OSMnx."""
    loader = OSMnxBoundaryLoader()
    return loader.get_multiple_city_boundaries()


if __name__ == "__main__":
    # Test the loader
    print("Testing OSMnx boundary loader...")
    
    # Test Houston
    houston = load_houston_osmnx_boundary()
    if houston:
        print(f"✅ Houston loaded: {houston['name']}")
        print(f"   Area: {houston['area_km2']:.1f} km²")
        print(f"   Population: {houston['population']:,}")
        print(f"   Centroid: ({houston['centroid'][0]:.3f}, {houston['centroid'][1]:.3f})")
    else:
        print("❌ Failed to load Houston")
    
    # Test multiple cities
    print("\nLoading multiple cities...")
    cities = load_major_cities_osmnx_boundaries()
    print(f"✅ Loaded {len(cities)} cities")
    
    for city_name, data in cities.items():
        print(f"   {city_name}: {data['area_km2']:.1f} km², Pop: {data['population']:,}")
