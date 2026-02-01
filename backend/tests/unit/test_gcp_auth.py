"""
Test script for GCP authentication and basic GCS operations.

This script tests:
- GCP authentication status
- Basic GCS operations
- Error handling for unauthenticated users
"""

import sys
import os
from pathlib import Path

# Add the parent directory to Python path
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from utils.gcp_utils import check_gcp_authentication, get_gcs_utils


def test_gcp_authentication():
    """Test GCP authentication and provide helpful feedback."""
    print("=" * 60)
    print("GCP Authentication Test")
    print("=" * 60)
    
    # Test authentication
    print("Checking GCP authentication...")
    is_authenticated = check_gcp_authentication()
    
    if is_authenticated:
        print("✅ GCP authentication successful!")
        print("You can now use GCS operations.")
        
        # Test basic GCS operations
        print("\nTesting basic GCS operations...")
        try:
            gcs_utils = get_gcs_utils()
            
            # Test listing buckets (this will work if authenticated)
            print("Testing bucket access...")
            # This is a safe operation that just tests connectivity
            buckets = gcs_utils.list_bucket_contents("smx-weather-data", prefix="")
            if buckets is not None:
                print(f"✅ Successfully connected to GCS. Found {len(buckets)} items in smx-weather-data bucket.")
            else:
                print("⚠️  Could not list bucket contents, but authentication appears to work.")
                
        except Exception as e:
            print(f"⚠️  Authentication successful but GCS operations failed: {e}")
    
    else:
        print("❌ GCP authentication failed!")
        print("\nTo fix this, run the following command:")
        print("gcloud auth application-default login")
        print("\nThis will open a browser window for you to authenticate with your Google account.")
        print("After authentication, run this test again.")
    
    print("\n" + "=" * 60)
    return is_authenticated


def test_gcs_operations():
    """Test basic GCS operations if authenticated."""
    print("\nTesting GCS Operations")
    print("-" * 30)
    
    try:
        gcs_utils = get_gcs_utils()
        
        # Test file existence check
        test_path = "gs://smx-weather-data/regions/metropolitan_regions/metropolitan_regions.shp"
        print(f"Checking if file exists: {test_path}")
        exists = gcs_utils.file_exists(test_path)
        print(f"File exists: {exists}")
        
        # Test listing bucket contents
        print("\nListing bucket contents (first 10 items):")
        contents = gcs_utils.list_bucket_contents("smx-weather-data", prefix="regions/")
        for i, item in enumerate(contents[:10]):
            print(f"  {i+1}. {item}")
        
        if len(contents) > 10:
            print(f"  ... and {len(contents) - 10} more items")
        
    except Exception as e:
        print(f"❌ GCS operations failed: {e}")


if __name__ == "__main__":
    print("GCP Utilities Test Script")
    print("This script will test your GCP authentication and basic GCS operations.\n")
    
    # Test authentication
    is_authenticated = test_gcp_authentication()
    
    # If authenticated, test operations
    if is_authenticated:
        test_gcs_operations()
    
    print("\nTest completed!")
