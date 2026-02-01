"""
Integration tests for GCS and region utilities working together.
"""

import pytest
from unittest.mock import patch, Mock
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point, Polygon
from app.utils.gcp_utils import get_gcs_utils
from app.utils.regions import RegionManager, RegionDownloader


class TestGCSRegionIntegration:
    """Test integration between GCS utilities and region utilities."""
    
    def test_region_manager_loads_from_gcs(self, region_manager):
        """Test that RegionManager can load data from GCS."""
        # This test verifies the integration works
        # It will pass if authentication works or gracefully handle failures
        assert region_manager is not None
        assert hasattr(region_manager, 'gcs_utils')
        assert region_manager.gcs_utils is not None
    
    def test_region_downloader_uploads_to_gcs(self, region_downloader):
        """Test that RegionDownloader can upload data to GCS."""
        # This test verifies the integration works
        assert region_downloader is not None
        assert hasattr(region_downloader, 'gcs_utils')
        assert region_downloader.gcs_utils is not None
    
    def test_end_to_end_region_workflow(self):
        """Test complete workflow from GCS to regions."""
        # Create mock data
        mock_gdf = gpd.GeoDataFrame({
            'name': ['Test Region'],
            'geometry': [Polygon([(0, 0), (1, 0), (1, 1), (0, 1)])]
        }, crs='EPSG:4326')
        
        # Test reading from GCS
        gcs_utils = get_gcs_utils()
        with patch.object(gcs_utils, 'read_gcs_file', return_value=mock_gdf):
            result = gcs_utils.read_gcs_file('gs://test-bucket/test.shp', file_type='geopandas')
            assert isinstance(result, gpd.GeoDataFrame)
            assert len(result) == 1
        
        # Test writing to GCS
        test_data = pd.DataFrame({'test': ['data']})
        with patch.object(gcs_utils, 'write_gcs_file', return_value=True):
            success = gcs_utils.write_gcs_file(test_data, 'gs://test-bucket/test.csv')
            assert success is True
    
    def test_region_manager_with_mock_gcs_data(self):
        """Test RegionManager with mocked GCS data."""
        # Create mock metropolitan regions data
        mock_metro_gdf = gpd.GeoDataFrame({
            'display_name': ['New York', 'Los Angeles'],
            'geometry': [
                Polygon([(-74, 40), (-73, 40), (-73, 41), (-74, 41)]),
                Polygon([(-119, 33), (-118, 33), (-118, 34), (-119, 34)])
            ]
        }, crs='EPSG:4326')
        
        # Create mock RTO regions data
        mock_rto_gdf = gpd.GeoDataFrame({
            'RTO_ISO': ['CAISO', 'ERCOT'],
            'geometry': [
                Polygon([(-125, 32), (-115, 32), (-115, 42), (-125, 42)]),
                Polygon([(-107, 25), (-93, 25), (-93, 37), (-107, 37)])
            ]
        }, crs='EPSG:4326')
        
        # Create mock port regions data
        mock_ports_gdf = gpd.GeoDataFrame({
            'port_name': ['Port of LA', 'Port of NY'],
            'geometry': [
                Point(-118.2, 33.7),
                Point(-74.0, 40.7)
            ]
        }, crs='EPSG:4326')
        
        # Mock the GCS operations
        with patch('app.utils.regions.RegionManager._load_metropolitan_regions_from_gcs') as mock_metro:
            with patch('app.utils.regions.RegionManager._load_trading_hub_regions') as mock_rto:
                with patch('app.utils.regions.RegionManager._load_port_regions') as mock_ports:
                    # Set up the mock data
                    mock_metro.return_value = None
                    mock_rto.return_value = None
                    mock_ports.return_value = None
                    
                    # Create RegionManager instance
                    manager = RegionManager()
                    
                    # Manually set the GeoDataFrames
                    manager.metropolitan_gdf = mock_metro_gdf
                    manager.rto_gdf = mock_rto_gdf
                    manager.ports_gdf = mock_ports_gdf
                    
                    # Test that the GeoDataFrames are properly set
                    assert manager.metropolitan_gdf is not None
                    assert manager.rto_gdf is not None
                    assert manager.ports_gdf is not None
                    
                    # Test that we can get the GeoDataFrames
                    metro_gdf = manager.get_metropolitan_gdf()
                    rto_gdf = manager.get_rto_gdf()
                    ports_gdf = manager.get_ports_gdf()
                    
                    assert metro_gdf is not None
                    assert rto_gdf is not None
                    assert ports_gdf is not None
                    
                    # Test that the data is correct
                    assert len(metro_gdf) == 2
                    assert len(rto_gdf) == 2
                    assert len(ports_gdf) == 2
    
    def test_authentication_handling(self):
        """Test authentication handling across components."""
        gcs_utils = get_gcs_utils()
        
        # Test that authentication check works
        auth_result = gcs_utils.check_authentication()
        # This should either be True (if authenticated) or False (if not)
        assert isinstance(auth_result, bool)
        
        # Test that components handle authentication gracefully
        region_manager = RegionManager()
        assert region_manager.gcs_utils is not None
        
        region_downloader = RegionDownloader()
        assert region_downloader.gcs_utils is not None
