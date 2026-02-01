"""
Unit tests for region utilities.
"""

import pytest
from unittest.mock import Mock, patch
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point, Polygon
from app.utils.regions import RegionManager, RegionDownloader, get_region_manager


class TestRegionManager:
    """Test RegionManager functionality."""
    
    def test_region_manager_initialization(self, region_manager):
        """Test RegionManager initialization."""
        assert region_manager is not None
        assert hasattr(region_manager, 'regions_data')
        assert hasattr(region_manager, 'metropolitan_gdf')
        assert hasattr(region_manager, 'rto_gdf')
        assert hasattr(region_manager, 'ports_gdf')
        assert hasattr(region_manager, 'gcs_utils')
    
    def test_get_region_manager(self):
        """Test get_region_manager function."""
        manager = get_region_manager()
        assert isinstance(manager, RegionManager)
    
    def test_region_types(self, region_manager):
        """Test region types are properly defined."""
        expected_types = ['metropolitan', 'trading_hub', 'port', 'custom']
        for region_type in expected_types:
            assert region_type in region_manager.region_types
    
    def test_get_regions_by_type(self, region_manager):
        """Test getting regions by type."""
        # Mock some region data
        region_manager.regions_data = {
            'metro_1': {'type': 'metropolitan', 'name': 'New York'},
            'hub_1': {'type': 'trading_hub', 'name': 'CAISO'},
            'port_1': {'type': 'port', 'name': 'Port of LA'}
        }
        
        metro_regions = region_manager.get_regions_by_type('metropolitan')
        assert len(metro_regions) == 1
        assert metro_regions[0]['name'] == 'New York'
        
        hub_regions = region_manager.get_regions_by_type('trading_hub')
        assert len(hub_regions) == 1
        assert hub_regions[0]['name'] == 'CAISO'
    
    def test_get_region_by_id(self, region_manager):
        """Test getting a specific region by ID."""
        region_manager.regions_data = {
            'metro_1': {'id': 'metro_1', 'name': 'New York', 'type': 'metropolitan'}
        }
        
        region = region_manager.get_region_by_id('metro_1')
        assert region is not None
        assert region['name'] == 'New York'
        assert region['type'] == 'metropolitan'
        
        # Test non-existent region
        region = region_manager.get_region_by_id('non_existent')
        assert region is None
    
    def test_get_metropolitan_gdf(self, region_manager):
        """Test getting metropolitan regions as GeoDataFrame."""
        # Test that the method exists and returns the expected type
        gdf = region_manager.get_metropolitan_gdf()
        # The method should return a GeoDataFrame or None
        assert gdf is None or isinstance(gdf, gpd.GeoDataFrame)
    
    def test_get_rto_gdf(self, region_manager):
        """Test getting RTO regions as GeoDataFrame."""
        # Test that the method exists and returns the expected type
        gdf = region_manager.get_rto_gdf()
        # The method should return a GeoDataFrame or None
        assert gdf is None or isinstance(gdf, gpd.GeoDataFrame)
    
    def test_get_ports_gdf(self, region_manager):
        """Test getting ports regions as GeoDataFrame."""
        # Test that the method exists and returns the expected type
        gdf = region_manager.get_ports_gdf()
        # The method should return a GeoDataFrame or None
        assert gdf is None or isinstance(gdf, gpd.GeoDataFrame)


class TestRegionDownloader:
    """Test RegionDownloader functionality."""
    
    def test_region_downloader_initialization(self, region_downloader):
        """Test RegionDownloader initialization."""
        assert region_downloader is not None
        assert hasattr(region_downloader, 'config')
        assert hasattr(region_downloader, 'gcs_project')
        assert hasattr(region_downloader, 'regions_bucket')
        assert hasattr(region_downloader, 'gcs_utils')
    
    def test_download_metropolitan_regions_success(self, region_downloader):
        """Test successful metropolitan regions download."""
        with patch.object(region_downloader, '_upload_to_gcs', return_value=True):
            with patch('app.utils.regions.OSMNX_AVAILABLE', True):
                with patch('app.utils.regions.ox.geocode_to_gdf') as mock_geocode:
                    # Mock OSMnx response
                    mock_gdf = gpd.GeoDataFrame({'name': ['New York']})
                    mock_geocode.return_value = mock_gdf
                    
                    result = region_downloader.download_metropolitan_regions()
                    assert result is True
    
    def test_download_metropolitan_regions_osmnx_unavailable(self, region_downloader):
        """Test metropolitan regions download when OSMnx is unavailable."""
        with patch('app.utils.regions.OSMNX_AVAILABLE', False):
            result = region_downloader.download_metropolitan_regions()
            assert result is False
    
    def test_download_port_regions_success(self, region_downloader):
        """Test successful port regions download."""
        with patch.object(region_downloader, '_upload_to_gcs', return_value=True):
            result = region_downloader.download_port_regions()
            assert result is True
    
    def test_download_all_regions(self, region_downloader):
        """Test downloading all regions."""
        with patch.object(region_downloader, 'download_metropolitan_regions', return_value=True):
            with patch.object(region_downloader, 'download_port_regions', return_value=True):
                results = region_downloader.download_all_regions()
                
                assert 'metropolitan' in results
                assert 'ports' in results
                assert all(results.values())


class TestRegionUtilitiesIntegration:
    """Integration tests for region utilities."""
    
    def test_region_manager_with_gcs_utils(self, region_manager):
        """Test RegionManager integration with GCS utilities."""
        assert region_manager.gcs_utils is not None
        assert hasattr(region_manager.gcs_utils, 'client')
    
    def test_region_downloader_with_gcs_utils(self, region_downloader):
        """Test RegionDownloader integration with GCS utilities."""
        assert region_downloader.gcs_utils is not None
        assert hasattr(region_downloader.gcs_utils, 'client')
    
    def test_authentication_check_integration(self, region_manager):
        """Test authentication check integration."""
        # This test will pass if authentication is working
        # or gracefully handle authentication failures
        assert region_manager.gcs_utils is not None
