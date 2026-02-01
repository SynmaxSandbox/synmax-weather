"""
Google Cloud Platform utilities for file operations and authentication.

This module provides utilities for:
- GCS file operations (read/write)
- Authentication management
- Bucket operations
- Error handling and logging
"""

import os
import tempfile
import io
from typing import Dict, Any, Optional, Union, List
from pathlib import Path
import logging
from loguru import logger

try:
    from google.cloud import storage
    from google.auth.exceptions import DefaultCredentialsError
    from google.api_core import exceptions as gcs_exceptions
    GOOGLE_CLOUD_AVAILABLE = True
except ImportError:
    GOOGLE_CLOUD_AVAILABLE = False
    logger.warning("google-cloud-storage not available - GCS functionality will be limited")

import geopandas as gpd
import pandas as pd
import yaml


class GCSUtils:
    """Utility class for Google Cloud Storage operations."""
    
    def __init__(self, project_id: Optional[str] = None, config_path: str = "data_config.yaml"):
        """
        Initialize GCS utilities.
        
        Args:
            project_id: GCS project ID (optional, will use default if not provided)
            config_path: Path to configuration file
        """
        self.project_id = project_id
        self.config = self._load_config(config_path)
        self.client = None
        self._initialize_client()
    
    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """Load configuration from YAML file."""
        possible_paths = [
            config_path,
            f"../{config_path}",
            f"../../{config_path}",
            os.path.join(os.path.dirname(__file__), "..", "..", config_path)
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                try:
                    with open(path, 'r') as file:
                        return yaml.safe_load(file)
                except Exception as e:
                    logger.warning(f"Could not load config from {path}: {e}")
                    continue
        
        logger.warning(f"Could not find config file in any of these paths: {possible_paths}")
        return {}
    
    def _initialize_client(self):
        """Initialize GCS client with proper authentication."""
        if not GOOGLE_CLOUD_AVAILABLE:
            logger.error("google-cloud-storage not available - cannot initialize GCS client")
            return
        
        try:
            # Initialize Google Cloud Storage client
            if self.project_id:
                self.client = storage.Client(project=self.project_id)
            else:
                # Try to get project from config
                config_project = self.config.get('gcs-project')
                if config_project:
                    self.client = storage.Client(project=config_project)
                else:
                    self.client = storage.Client()
            
            logger.info("Google Cloud Storage client initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Google Cloud Storage client: {e}")
            self.client = None
    
    def check_authentication(self) -> bool:
        """
        Check if GCP authentication is properly configured.
        
        Returns:
            True if authenticated, False otherwise
        """
        if not GOOGLE_CLOUD_AVAILABLE:
            logger.error("google-cloud-storage not available")
            return False
        
        try:
            # Try to list buckets to test authentication
            if self.client:
                # This will raise an exception if not authenticated
                list(self.client.list_buckets())
                logger.info("GCP authentication successful")
                return True
            else:
                logger.error("GCS client not initialized")
                return False
        except Exception as e:
            logger.error(f"GCP authentication failed: {e}")
            logger.error("Please run: gcloud auth application-default login")
            return False
    
    def read_gcs_file(self, gcs_path: str, file_type: str = "auto") -> Union[gpd.GeoDataFrame, pd.DataFrame, bytes]:
        """
        Read a file from Google Cloud Storage.
        
        Args:
            gcs_path: Full GCS path (e.g., 'gs://bucket-name/path/to/file.shp')
            file_type: Type of file ('geopandas', 'pandas', 'bytes', 'auto')
        
        Returns:
            File content as GeoDataFrame, DataFrame, or bytes
        """
        if not self.client:
            raise RuntimeError("GCS client not initialized")
        
        # Extract bucket and file path
        if gcs_path.startswith('gs://'):
            gcs_path = gcs_path[5:]  # Remove 'gs://' prefix
        
        bucket_name, file_path = gcs_path.split('/', 1)
        bucket = self.client.bucket(bucket_name)
        
        # Create temporary directory for local files
        with tempfile.TemporaryDirectory() as temp_dir:
            # Download the main file
            local_file = os.path.join(temp_dir, os.path.basename(file_path))
            blob = bucket.blob(file_path)
            blob.download_to_filename(local_file)
            
            # For shapefiles, we need to download all associated files
            if file_path.endswith('.shp') or file_type == 'geopandas':
                base_path = file_path.replace('.shp', '')
                for ext in ['.shx', '.dbf', '.prj', '.cpg']:
                    try:
                        ext_blob = bucket.blob(f"{base_path}{ext}")
                        if ext_blob.exists():
                            ext_blob.download_to_filename(
                                os.path.join(temp_dir, os.path.basename(f"{base_path}{ext}")))
                    except Exception:
                        # Some files might not exist (like .cpg)
                        pass
                
                # Read as GeoDataFrame
                return gpd.read_file(local_file)
            
            elif file_path.endswith(('.csv', '.json', '.parquet')) or file_type == 'pandas':
                if file_path.endswith('.csv'):
                    return pd.read_csv(local_file)
                elif file_path.endswith('.json'):
                    return pd.read_json(local_file)
                elif file_path.endswith('.parquet'):
                    return pd.read_parquet(local_file)
                else:
                    return pd.read_csv(local_file)  # Default to CSV
            
            elif file_type == 'bytes':
                with open(local_file, 'rb') as f:
                    return f.read()
            
            else:
                # Auto-detect file type
                if file_path.endswith('.shp'):
                    return gpd.read_file(local_file)
                elif file_path.endswith('.csv'):
                    return pd.read_csv(local_file)
                elif file_path.endswith('.json'):
                    return pd.read_json(local_file)
                elif file_path.endswith('.parquet'):
                    return pd.read_parquet(local_file)
                else:
                    # Default to reading as bytes
                    with open(local_file, 'rb') as f:
                        return f.read()
    
    def write_gcs_file(self, data: Union[gpd.GeoDataFrame, pd.DataFrame, bytes], 
                      gcs_path: str, file_type: str = "auto") -> bool:
        """
        Write data to Google Cloud Storage.
        
        Args:
            data: Data to write (GeoDataFrame, DataFrame, or bytes)
            gcs_path: Full GCS path (e.g., 'gs://bucket-name/path/to/file.shp')
            file_type: Type of file ('geopandas', 'pandas', 'bytes', 'auto')
        
        Returns:
            True if successful, False otherwise
        """
        if not self.client:
            logger.error("GCS client not initialized")
            return False
        
        # Extract bucket and file path
        if gcs_path.startswith('gs://'):
            gcs_path = gcs_path[5:]  # Remove 'gs://' prefix
        
        bucket_name, file_path = gcs_path.split('/', 1)
        bucket = self.client.bucket(bucket_name)
        
        try:
            # Create temporary directory for local files
            with tempfile.TemporaryDirectory() as temp_dir:
                local_file = os.path.join(temp_dir, os.path.basename(file_path))
                
                # Write data based on type
                if isinstance(data, gpd.GeoDataFrame) or file_type == 'geopandas':
                    data.to_file(local_file)
                    
                    # Upload the shapefile and its associated files
                    for ext in ['.shp', '.shx', '.dbf', '.prj', '.cpg']:
                        local_file_with_ext = local_file.replace('.shp', ext)
                        if os.path.exists(local_file_with_ext):
                            gcs_file_path = file_path.replace(os.path.basename(file_path), os.path.basename(local_file_with_ext))
                            blob = bucket.blob(gcs_file_path)
                            blob.upload_from_filename(local_file_with_ext)
                            logger.info(f"Uploaded {ext} file to gs://{bucket_name}/{gcs_file_path}")
                
                elif isinstance(data, pd.DataFrame) or file_type == 'pandas':
                    if file_path.endswith('.csv'):
                        data.to_csv(local_file, index=False)
                    elif file_path.endswith('.json'):
                        data.to_json(local_file, orient='records')
                    elif file_path.endswith('.parquet'):
                        data.to_parquet(local_file, index=False)
                    else:
                        # Default to CSV
                        data.to_csv(local_file, index=False)
                    
                    # Upload the file
                    blob = bucket.blob(file_path)
                    blob.upload_from_filename(local_file)
                    logger.info(f"Uploaded file to gs://{bucket_name}/{file_path}")
                
                elif isinstance(data, bytes) or file_type == 'bytes':
                    with open(local_file, 'wb') as f:
                        f.write(data)
                    
                    # Upload the file
                    blob = bucket.blob(file_path)
                    blob.upload_from_filename(local_file)
                    logger.info(f"Uploaded file to gs://{bucket_name}/{file_path}")
                
                else:
                    logger.error(f"Unsupported data type: {type(data)}")
                    return False
                
                return True
                
        except Exception as e:
            logger.error(f"Error writing to GCS: {e}")
            return False
    
    def list_bucket_contents(self, bucket_name: str, prefix: str = "") -> List[str]:
        """
        List contents of a GCS bucket.
        
        Args:
            bucket_name: Name of the bucket
            prefix: Optional prefix to filter files
        
        Returns:
            List of file paths in the bucket
        """
        if not self.client:
            logger.error("GCS client not initialized")
            return []
        
        try:
            bucket = self.client.bucket(bucket_name)
            blobs = bucket.list_blobs(prefix=prefix)
            return [f"gs://{bucket_name}/{blob.name}" for blob in blobs]
        except Exception as e:
            logger.error(f"Error listing bucket contents: {e}")
            return []
    
    def file_exists(self, gcs_path: str) -> bool:
        """
        Check if a file exists in GCS.
        
        Args:
            gcs_path: Full GCS path (e.g., 'gs://bucket-name/path/to/file.shp')
        
        Returns:
            True if file exists, False otherwise
        """
        if not self.client:
            return False
        
        # Extract bucket and file path
        if gcs_path.startswith('gs://'):
            gcs_path = gcs_path[5:]  # Remove 'gs://' prefix
        
        bucket_name, file_path = gcs_path.split('/', 1)
        
        try:
            bucket = self.client.bucket(bucket_name)
            blob = bucket.blob(file_path)
            return blob.exists()
        except Exception as e:
            logger.error(f"Error checking file existence: {e}")
            return False
    
    def delete_file(self, gcs_path: str) -> bool:
        """
        Delete a file from GCS.
        
        Args:
            gcs_path: Full GCS path (e.g., 'gs://bucket-name/path/to/file.shp')
        
        Returns:
            True if successful, False otherwise
        """
        if not self.client:
            logger.error("GCS client not initialized")
            return False
        
        # Extract bucket and file path
        if gcs_path.startswith('gs://'):
            gcs_path = gcs_path[5:]  # Remove 'gs://' prefix
        
        bucket_name, file_path = gcs_path.split('/', 1)
        
        try:
            bucket = self.client.bucket(bucket_name)
            blob = bucket.blob(file_path)
            blob.delete()
            logger.info(f"Deleted file: {gcs_path}")
            return True
        except Exception as e:
            logger.error(f"Error deleting file: {e}")
            return False


def get_gcs_utils(project_id: Optional[str] = None, config_path: str = "data_config.yaml") -> GCSUtils:
    """
    Get a configured GCS utilities instance.
    
    Args:
        project_id: GCS project ID (optional)
        config_path: Path to configuration file
    
    Returns:
        Configured GCSUtils instance
    """
    return GCSUtils(project_id=project_id, config_path=config_path)


def check_gcp_authentication(project_id: Optional[str] = None) -> bool:
    """
    Check GCP authentication status and provide helpful error messages.
    
    Args:
        project_id: GCS project ID (optional)
    
    Returns:
        True if authenticated, False otherwise
    """
    gcs_utils = get_gcs_utils(project_id=project_id)
    return gcs_utils.check_authentication()


# Backward compatibility functions
def read_gcs_file(gcs_path: str, project_id: str = None) -> gpd.GeoDataFrame:
    """
    Read a geospatial file from Google Cloud Storage with proper authentication.
    
    Args:
        gcs_path: Full GCS path (e.g., 'gs://bucket-name/path/to/file.shp')
        project_id: GCS project ID (optional, will use default if not provided)
    
    Returns:
        GeoDataFrame containing the geospatial data
    """
    gcs_utils = get_gcs_utils(project_id=project_id)
    return gcs_utils.read_gcs_file(gcs_path, file_type='geopandas')
