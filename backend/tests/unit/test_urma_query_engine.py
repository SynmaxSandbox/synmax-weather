"""
Unit tests for URMA Query Engine

This module provides comprehensive test coverage for the URMAQueryEngine class,
including date range validation, cache logic, regional statistics calculation,
and error handling.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock, mock_open
import tempfile
import os
from pathlib import Path

# Import the module under test
from app.utils.urma_query_engine import URMAQueryEngine, get_urma_query_engine


class TestURMAQueryEngine:
    """Test cases for URMAQueryEngine class."""
    
    @pytest.fixture
    def mock_region_manager(self):
        """Mock region manager for testing."""
        mock_manager = Mock()
        mock_manager.get_region_by_id.return_value = {
            'id': 'metro_1',
            'name': 'Houston',
            'type': 'metropolitan',
            'geometry': {
                'type': 'Polygon',
                'coordinates': [[[-95.5, 29.5], [-95.0, 29.5], [-95.0, 30.0], [-95.5, 30.0], [-95.5, 29.5]]]
            }
        }
        mock_manager.get_all_regions.return_value = [
            {'id': 'metro_1', 'name': 'Houston', 'type': 'metropolitan'},
            {'id': 'metro_2', 'name': 'New York', 'type': 'metropolitan'}
        ]
        return mock_manager
    
    @pytest.fixture
    def mock_spatial_analyzer(self):
        """Mock spatial analyzer for testing."""
        mock_analyzer = Mock()
        mock_analyzer.create_spatial_mask.return_value = np.array([[True, True], [True, False]])
        return mock_analyzer
    
    
    @pytest.fixture
    def query_engine(self, mock_region_manager, mock_spatial_analyzer):
        """Create URMAQueryEngine instance with mocked dependencies."""
        with patch('app.utils.urma_query_engine.get_region_manager', return_value=mock_region_manager), \
             patch('app.utils.urma_query_engine.get_urma_analyzer', return_value=mock_spatial_analyzer), \
             patch('app.utils.urma_query_engine.HERBIE_AVAILABLE', True):
            
            engine = URMAQueryEngine()
            return engine
    
    def test_init_success(self, query_engine):
        """Test successful initialization of URMAQueryEngine."""
        assert query_engine.model == 'urma'
        assert query_engine.product == 'anl'
        assert query_engine.fxx == 0
        assert 'temperature' in query_engine.available_variables
    
    def test_init_herbie_not_available(self):
        """Test initialization when Herbie is not available."""
        with patch('app.utils.urma_query_engine.HERBIE_AVAILABLE', False):
            with pytest.raises(ImportError, match="Herbie is required"):
                URMAQueryEngine()
    
    def test_normalize_variables(self, query_engine):
        """Test variable name normalization."""
        # Test lowercase conversion
        result = query_engine._normalize_variables(['temperature', 'humidity'])
        assert result == ['TMP:2 m', 'RH:2 m']
        
        # Test already normalized names
        result = query_engine._normalize_variables(['TMP:2 m', 'RH:2 m'])
        assert result == ['TMP:2 m', 'RH:2 m']
        
        # Test unknown variable
        result = query_engine._normalize_variables(['unknown_var'])
        assert result == []
    
    def test_geojson_to_shapely_polygon(self, query_engine):
        """Test GeoJSON to Shapely conversion for Polygon."""
        geojson = {
            'type': 'Polygon',
            'coordinates': [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]
        }
        
        geom = query_engine._geojson_to_shapely(geojson)
        assert geom.geom_type == 'Polygon'
        assert geom.area == 1.0
    
    def test_geojson_to_shapely_multipolygon(self, query_engine):
        """Test GeoJSON to Shapely conversion for MultiPolygon."""
        geojson = {
            'type': 'MultiPolygon',
            'coordinates': [[[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]]
        }
        
        geom = query_engine._geojson_to_shapely(geojson)
        assert geom.geom_type == 'MultiPolygon'
        assert geom.area == 1.0
    
    def test_geojson_to_shapely_invalid_type(self, query_engine):
        """Test GeoJSON to Shapely conversion with invalid geometry type."""
        geojson = {
            'type': 'Point',
            'coordinates': [0, 0]
        }
        
        with pytest.raises(ValueError, match="Unsupported geometry type"):
            query_engine._geojson_to_shapely(geojson)
    
    
    def test_query_urma_timeseries_invalid_date_range(self, query_engine):
        """Test query with invalid date range."""
        start_date = datetime.now()
        end_date = start_date - timedelta(days=1)  # End before start
        
        with pytest.raises(ValueError, match="start_date must be before end_date"):
            query_engine.query_urma_timeseries(
                start_date=start_date,
                end_date=end_date,
                region_id='metro_1',
                variables=['temperature']
            )
    
    def test_query_urma_timeseries_date_range_too_long(self, query_engine):
        """Test query with date range exceeding maximum days."""
        start_date = datetime.now() - timedelta(days=100)
        end_date = datetime.now()
        
        with pytest.raises(ValueError, match="Date range cannot exceed 90 days"):
            query_engine.query_urma_timeseries(
                start_date=start_date,
                end_date=end_date,
                region_id='metro_1',
                variables=['temperature']
            )
    
    def test_query_urma_timeseries_region_not_found(self, query_engine, mock_region_manager):
        """Test query with non-existent region."""
        mock_region_manager.get_region_by_id.return_value = None
        
        with pytest.raises(ValueError, match="Region metro_999 not found"):
            query_engine.query_urma_timeseries(
                start_date=datetime.now() - timedelta(days=1),
                end_date=datetime.now(),
                region_id='metro_999',
                variables=['temperature']
            )
    
    @patch('app.utils.urma_query_engine.Herbie')
    def test_fetch_urma_data_success(self, mock_herbie_class, query_engine):
        """Test successful URMA data fetching."""
        # Mock Herbie instance
        mock_herbie = Mock()
        mock_herbie_class.return_value = mock_herbie
        
        # Mock xarray dataset
        mock_ds = Mock()
        mock_ds.data_vars = {'t2m': Mock()}
        mock_ds.coords = {'latitude': Mock(), 'longitude': Mock()}
        mock_herbie.xarray.return_value = mock_ds
        
        # Mock file operations
        with patch('xr.open_dataset') as mock_open, \
             patch('xr.Dataset.to_netcdf') as mock_to_netcdf, \
             patch.object(Path, 'exists', return_value=False):
            
            timestamp = datetime.now()
            result = query_engine._fetch_urma_data(timestamp)
            
            assert result == mock_ds
            mock_herbie_class.assert_called_once()
            mock_herbie.xarray.assert_called_once_with(verbose=False)
    
    
    def test_calculate_regional_stats_success(self, query_engine, mock_spatial_analyzer):
        """Test successful regional statistics calculation."""
        # Mock xarray dataset
        mock_ds = Mock()
        mock_ds.data_vars = {'t2m': Mock()}
        mock_ds.coords = {'latitude': Mock(), 'longitude': Mock()}
        
        # Mock variable data
        mock_var = Mock()
        mock_var.attrs = {'units': 'K'}
        mock_var.values = np.array([[280, 285], [290, 295]])
        mock_ds.__getitem__.return_value = mock_var
        
        # Mock region data
        region_data = {
            'geometry': {
                'type': 'Polygon',
                'coordinates': [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]
            }
        }
        
        variables = ['TMP:2 m']
        
        result = query_engine._calculate_regional_stats(mock_ds, region_data, variables)
        
        assert 't2m' in result
        assert 'mean' in result['t2m']
        assert 'median' in result['t2m']
        assert 'variance' in result['t2m']
        assert 'units' in result['t2m']
        assert result['t2m']['units'] == 'K'
    
    def test_calculate_regional_stats_no_valid_data(self, query_engine, mock_spatial_analyzer):
        """Test regional statistics calculation with no valid data."""
        # Mock xarray dataset with NaN values
        mock_ds = Mock()
        mock_ds.data_vars = {'t2m': Mock()}
        mock_ds.coords = {'latitude': Mock(), 'longitude': Mock()}
        
        # Mock variable data with all NaN values
        mock_var = Mock()
        mock_var.attrs = {'units': 'K'}
        mock_var.values = np.array([[np.nan, np.nan], [np.nan, np.nan]])
        mock_ds.__getitem__.return_value = mock_var
        
        # Mock region data
        region_data = {
            'geometry': {
                'type': 'Polygon',
                'coordinates': [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]
            }
        }
        
        variables = ['TMP:2 m']
        
        result = query_engine._calculate_regional_stats(mock_ds, region_data, variables)
        
        assert 't2m' in result
        assert np.isnan(result['t2m']['mean'])
        assert np.isnan(result['t2m']['median'])
        assert np.isnan(result['t2m']['variance'])
        assert result['t2m']['valid_points'] == 0
    
    def test_regionmask_masking(self, query_engine):
        """Test that the spatial analyzer uses regionmask for masking."""
        # Mock xarray dataset
        mock_ds = Mock()
        mock_ds.coords = {'latitude': Mock(), 'longitude': Mock()}
        mock_ds.data_vars = {'t2m': Mock()}
        
        # Mock region geometry
        region_data = {
            'geometry': {
                'type': 'Polygon',
                'coordinates': [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]
            }
        }
        
        # Test that create_spatial_mask is called with the dataset and geometry
        with patch.object(query_engine.spatial_analyzer, 'create_spatial_mask') as mock_create_mask:
            mock_create_mask.return_value = np.array([[1, 1], [1, 0]])  # regionmask returns 1 for inside, 0 for outside
            
            query_engine._calculate_regional_stats(mock_ds, region_data, ['TMP:2 m'])
            
            # Verify that create_spatial_mask was called
            mock_create_mask.assert_called_once()
            call_args = mock_create_mask.call_args
            assert call_args[0][0] == mock_ds  # First argument should be the dataset
    
    def test_get_available_regions(self, query_engine, mock_region_manager):
        """Test getting available regions."""
        result = query_engine.get_available_regions()
        
        assert result == mock_region_manager.get_all_regions.return_value
        mock_region_manager.get_all_regions.assert_called_once()
    
    def test_get_available_variables(self, query_engine):
        """Test getting available variables."""
        result = query_engine.get_available_variables()
        
        assert isinstance(result, dict)
        assert 'temperature' in result
        assert 'humidity' in result
        assert 'u_wind' in result
        assert 'v_wind' in result
    
    def test_get_region_info(self, query_engine, mock_region_manager):
        """Test getting region information."""
        result = query_engine.get_region_info('metro_1')
        
        assert result == mock_region_manager.get_region_by_id.return_value
        mock_region_manager.get_region_by_id.assert_called_once_with('metro_1')


class TestURMAQueryEngineIntegration:
    """Integration tests for URMAQueryEngine."""
    
    @pytest.fixture
    def temp_cache_dir(self):
        """Create temporary cache directory for testing."""
        with tempfile.TemporaryDirectory() as temp_dir:
            yield Path(temp_dir)
    
    def test_get_urma_query_engine(self):
        """Test the get_urma_query_engine function."""
        with patch('app.utils.urma_query_engine.URMAQueryEngine') as mock_class:
            mock_instance = Mock()
            mock_class.return_value = mock_instance
            
            result = get_urma_query_engine()
            
            assert result == mock_instance
            mock_class.assert_called_once_with(config_path="data_config.yaml")
    
    def test_get_urma_query_engine_with_config(self):
        """Test the get_urma_query_engine function with custom config."""
        with patch('app.utils.urma_query_engine.URMAQueryEngine') as mock_class:
            mock_instance = Mock()
            mock_class.return_value = mock_instance
            
            result = get_urma_query_engine(config_path="custom_config.yaml")
            
            assert result == mock_instance
            mock_class.assert_called_once_with(config_path="custom_config.yaml")


class TestURMAQueryEngineErrorHandling:
    """Test error handling scenarios."""
    
    def test_herbie_import_error(self):
        """Test handling of Herbie import error."""
        with patch('app.utils.urma_query_engine.HERBIE_AVAILABLE', False):
            with pytest.raises(ImportError, match="Herbie is required"):
                URMAQueryEngine()
    
    def test_invalid_config_path(self):
        """Test handling of invalid config path."""
        with patch('app.utils.urma_query_engine.HERBIE_AVAILABLE', True), \
             patch('app.utils.urma_query_engine.get_region_manager') as mock_rm, \
             patch('app.utils.urma_query_engine.get_urma_analyzer') as mock_ua:
            
            # Mock dependencies
            mock_rm.return_value = Mock()
            mock_ua.return_value = Mock()
            
            # This should not raise an error even with invalid config
            engine = URMAQueryEngine(config_path="nonexistent_config.yaml")
            assert engine is not None


if __name__ == "__main__":
    pytest.main([__file__])
