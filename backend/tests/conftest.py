"""
Pytest configuration and shared fixtures for the weather data project.
"""

import sys
import os
from pathlib import Path
import pytest

# Add the project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "app"))

# Import project modules
from app.utils.gcp_utils import get_gcs_utils, check_gcp_authentication
from app.utils.regions import RegionManager, RegionDownloader


@pytest.fixture
def gcs_utils():
    """Provide a GCS utilities instance for testing."""
    return get_gcs_utils()


@pytest.fixture
def region_manager():
    """Provide a region manager instance for testing."""
    return RegionManager()


@pytest.fixture
def region_downloader():
    """Provide a region downloader instance for testing."""
    return RegionDownloader()


@pytest.fixture
def test_bucket_name():
    """Provide the test bucket name."""
    return "smx-weather-data"


@pytest.fixture
def test_gcs_path():
    """Provide a test GCS path."""
    return "gs://smx-weather-data/test-data/test_file.csv"
