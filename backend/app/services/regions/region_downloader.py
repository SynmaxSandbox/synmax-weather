import yaml
import osmnx as ox
import geopandas as gpd
import pandas as pd
import gcsfs
import tempfile
import os


with open('data_config.yaml', 'r') as file:
    data_config = yaml.safe_load(file)

fs = gcsfs.GCSFileSystem(project=data_config['gcs-project'])
regions_bucket = data_config['gcs-buckets']['regions']

all_regions = []
for region in data_config['metropolitan_regions']['names']:
    gdf = ox.geocode_to_gdf(region)
    all_regions.append(gdf)

all_regions = gpd.GeoDataFrame(pd.concat(all_regions))

# Get the GCS file path from config
gcs_file_path = data_config['metropolitan_regions']['gcs-path']
# Extract filename and directory from the path
gcs_filename = os.path.basename(gcs_file_path)  # Gets 'metropolitan_regions.shp'
gcs_directory = os.path.dirname(gcs_file_path)  # Gets 'metropolitan_regions'

# Save to temporary local file first, then upload to GCS
with tempfile.TemporaryDirectory() as temp_dir:
    local_file = os.path.join(temp_dir, gcs_filename)
    all_regions.to_file(local_file)
    
    # Upload the shapefile and its associated files to GCS
    for ext in ['.shp', '.shx', '.dbf', '.prj', '.cpg']:
        local_file_with_ext = local_file.replace('.shp', ext)
        if os.path.exists(local_file_with_ext):
            # Construct the full GCS path
            gcs_file = f'{regions_bucket}/{gcs_directory}/{gcs_filename.replace(".shp", ext)}'
            fs.put(local_file_with_ext, gcs_file)
            print(f"Uploaded {ext} file to {gcs_file}")

print(f"Successfully uploaded metropolitan regions shapefile to GCS bucket at {regions_bucket}/{gcs_file_path}")