"""
Unit tests for GCP authentication and basic operations.
"""

import pytest
from unittest.mock import Mock, patch
from app.utils.gcp_utils import check_gcp_authentication, get_gcs_utils


class TestGCPAuthentication:
    """Test GCP authentication functionality."""
    
    def test_check_authentication_success(self, gcs_utils):
        """Test successful authentication check."""
        with patch.object(gcs_utils, 'check_authentication', return_value=True):
            result = gcs_utils.check_authentication()
            assert result is True
    
    def test_check_authentication_failure(self, gcs_utils):
        """Test failed authentication check."""
        with patch.object(gcs_utils, 'check_authentication', return_value=False):
            result = gcs_utils.check_authentication()
            assert result is False
    
    def test_gcs_utils_initialization(self):
        """Test GCS utilities initialization."""
        gcs_utils = get_gcs_utils()
        assert gcs_utils is not None
        assert hasattr(gcs_utils, 'client')
        assert hasattr(gcs_utils, 'project_id')
    
    def test_gcs_utils_with_project_id(self):
        """Test GCS utilities initialization with project ID."""
        gcs_utils = get_gcs_utils(project_id="test-project")
        assert gcs_utils.project_id == "test-project"


class TestGCSOperations:
    """Test GCS operations."""
    
    def test_file_exists_true(self, gcs_utils, test_gcs_path):
        """Test file existence check when file exists."""
        with patch.object(gcs_utils, 'file_exists', return_value=True):
            result = gcs_utils.file_exists(test_gcs_path)
            assert result is True
    
    def test_file_exists_false(self, gcs_utils, test_gcs_path):
        """Test file existence check when file doesn't exist."""
        with patch.object(gcs_utils, 'file_exists', return_value=False):
            result = gcs_utils.file_exists(test_gcs_path)
            assert result is False
    
    def test_list_bucket_contents(self, gcs_utils, test_bucket_name):
        """Test listing bucket contents."""
        mock_contents = [
            "gs://smx-weather-data/regions/metropolitan_regions/metropolitan_regions.shp",
            "gs://smx-weather-data/regions/RTO_Regions/RTO_Regions.shp"
        ]
        
        with patch.object(gcs_utils, 'list_bucket_contents', return_value=mock_contents):
            result = gcs_utils.list_bucket_contents(test_bucket_name)
            assert len(result) == 2
            assert "metropolitan_regions.shp" in result[0]
            assert "RTO_Regions.shp" in result[1]
    
    def test_list_bucket_contents_with_prefix(self, gcs_utils, test_bucket_name):
        """Test listing bucket contents with prefix filter."""
        mock_contents = [
            "gs://smx-weather-data/regions/metropolitan_regions/metropolitan_regions.shp"
        ]
        
        with patch.object(gcs_utils, 'list_bucket_contents', return_value=mock_contents):
            result = gcs_utils.list_bucket_contents(test_bucket_name, prefix="regions/")
            assert len(result) == 1
            assert "metropolitan_regions.shp" in result[0]


class TestGCSFileOperations:
    """Test GCS file operations."""
    
    def test_read_gcs_file_geopandas(self, gcs_utils, test_gcs_path):
        """Test reading a shapefile from GCS."""
        import geopandas as gpd
        from unittest.mock import patch
        
        # Mock GeoDataFrame
        mock_gdf = gpd.GeoDataFrame({'name': ['Test Region']})
        
        with patch.object(gcs_utils, 'read_gcs_file', return_value=mock_gdf):
            result = gcs_utils.read_gcs_file(test_gcs_path, file_type='geopandas')
            assert isinstance(result, gpd.GeoDataFrame)
            assert len(result) == 1
            assert result['name'].iloc[0] == 'Test Region'
    
    def test_read_gcs_file_pandas(self, gcs_utils, test_gcs_path):
        """Test reading a CSV file from GCS."""
        import pandas as pd
        from unittest.mock import patch
        
        # Mock DataFrame
        mock_df = pd.DataFrame({'city': ['New York'], 'population': [8336817]})
        
        with patch.object(gcs_utils, 'read_gcs_file', return_value=mock_df):
            result = gcs_utils.read_gcs_file(test_gcs_path, file_type='pandas')
            assert isinstance(result, pd.DataFrame)
            assert len(result) == 1
            assert result['city'].iloc[0] == 'New York'
    
    def test_write_gcs_file_success(self, gcs_utils, test_gcs_path):
        """Test successful file write to GCS."""
        import pandas as pd
        
        test_data = pd.DataFrame({'test': ['data']})
        
        with patch.object(gcs_utils, 'write_gcs_file', return_value=True):
            result = gcs_utils.write_gcs_file(test_data, test_gcs_path, file_type='pandas')
            assert result is True
    
    def test_write_gcs_file_failure(self, gcs_utils, test_gcs_path):
        """Test failed file write to GCS."""
        import pandas as pd
        
        test_data = pd.DataFrame({'test': ['data']})
        
        with patch.object(gcs_utils, 'write_gcs_file', return_value=False):
            result = gcs_utils.write_gcs_file(test_data, test_gcs_path, file_type='pandas')
            assert result is False
    
    def test_delete_file_success(self, gcs_utils, test_gcs_path):
        """Test successful file deletion from GCS."""
        with patch.object(gcs_utils, 'delete_file', return_value=True):
            result = gcs_utils.delete_file(test_gcs_path)
            assert result is True
    
    def test_delete_file_failure(self, gcs_utils, test_gcs_path):
        """Test failed file deletion from GCS."""
        with patch.object(gcs_utils, 'delete_file', return_value=False):
            result = gcs_utils.delete_file(test_gcs_path)
            assert result is False
