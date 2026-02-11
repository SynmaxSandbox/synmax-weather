"""
Kerchunk Reference Store for URMA Data

Manages Kerchunk virtual Zarr references that enable lazy, byte-range reads
of URMA GRIB2 files on NOAA S3 without downloading full files.

Each GRIB2 file contains multiple messages (one per variable). Kerchunk's
scan_grib() produces one reference dict per message. We store them all in
a single JSON, then at open time we open each message as a separate dataset
and merge them into one combined xarray Dataset.

Supports reading references from either local disk or GCS.
"""

import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import fsspec
import numpy as np
import xarray as xr
from loguru import logger

# Default GCS location for shared references
DEFAULT_GCS_BUCKET = "smx-weather-data"
DEFAULT_GCS_PREFIX = "kerchunk_refs/urma"


class KerchunkStore:
    """
    Service for loading and using Kerchunk references to open URMA datasets
    lazily from NOAA S3.

    Reads reference JSONs from GCS (default) or local disk.
    """

    def __init__(
        self,
        refs_dir: str = None,
        gcs_bucket: str = None,
        gcs_prefix: str = None,
    ):
        """
        Initialize the Kerchunk store.

        If gcs_bucket is provided (or neither refs_dir nor gcs_bucket is set),
        references are read from GCS. If refs_dir is provided, references are
        read from local disk.

        Args:
            refs_dir: Path to local directory containing Kerchunk reference JSONs.
            gcs_bucket: GCS bucket name. Defaults to smx-weather-data.
            gcs_prefix: GCS prefix within bucket. Defaults to kerchunk_refs/urma.
        """
        if refs_dir is not None:
            # Explicit local mode
            self.use_gcs = False
            self.refs_dir = Path(refs_dir)
            self._gcs_fs = None
            self._gcs_base = None
            logger.info(f"KerchunkStore initialized with local refs_dir: {self.refs_dir}")
        else:
            # GCS mode (default)
            self.use_gcs = True
            self.refs_dir = None
            self._gcs_bucket = gcs_bucket or DEFAULT_GCS_BUCKET
            self._gcs_prefix = gcs_prefix or DEFAULT_GCS_PREFIX
            self._gcs_base = f"{self._gcs_bucket}/{self._gcs_prefix}"

            import gcsfs
            self._gcs_fs = gcsfs.GCSFileSystem()
            logger.info(f"KerchunkStore initialized with GCS: gs://{self._gcs_base}/")

    def _ref_path(self, timestamp: datetime) -> str:
        """Get the path to the reference JSON for a given timestamp."""
        date_dir = timestamp.strftime("%Y%m%d")
        hour_file = f"{timestamp.strftime('%H')}.json"

        if self.use_gcs:
            return f"{self._gcs_base}/{date_dir}/{hour_file}"
        else:
            return str(self.refs_dir / date_dir / hour_file)

    def has_reference(self, timestamp: datetime) -> bool:
        """Check if a Kerchunk reference exists for a given timestamp."""
        ref_path = self._ref_path(timestamp)
        if self.use_gcs:
            return self._gcs_fs.exists(ref_path)
        else:
            return Path(ref_path).exists()

    def _load_ref_json(self, timestamp: datetime) -> Optional[dict]:
        """Load the reference JSON for a given timestamp."""
        ref_path = self._ref_path(timestamp)

        try:
            if self.use_gcs:
                if not self._gcs_fs.exists(ref_path):
                    return None
                with self._gcs_fs.open(ref_path, "r") as f:
                    return json.load(f)
            else:
                local_path = Path(ref_path)
                if not local_path.exists():
                    return None
                with open(local_path, "r") as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Error loading reference JSON for {timestamp}: {e}")
            return None

    def _open_single_message(self, msg_ref: dict) -> Optional[xr.Dataset]:
        """Open a single GRIB message reference as an xarray Dataset."""
        try:
            fs = fsspec.filesystem(
                "reference",
                fo=msg_ref,
                remote_protocol="s3",
                remote_options={"anon": True},
            )
            mapper = fs.get_mapper("")
            ds = xr.open_dataset(
                mapper,
                engine="zarr",
                backend_kwargs={"consolidated": False},
            )
            return ds
        except Exception as e:
            logger.debug(f"Error opening single message reference: {e}")
            return None

    def open_dataset(
        self,
        timestamp: datetime,
        variables: Optional[List[str]] = None,
    ) -> Optional[xr.Dataset]:
        """
        Open a single URMA timestamp as xarray Dataset via Kerchunk.

        Data is lazily loaded from S3 -- only fetches bytes when .values is accessed.
        Opens each GRIB message as a separate dataset and merges them.

        Args:
            timestamp: The datetime to open.
            variables: Optional list of variable names to select from the dataset.

        Returns:
            xarray Dataset or None if reference not found.
        """
        ref_data = self._load_ref_json(timestamp)
        if ref_data is None:
            logger.warning(f"No Kerchunk reference found for {timestamp}")
            return None

        try:
            # Extract individual message references
            msg_refs = []
            for key in sorted(ref_data.keys()):
                if key.startswith("message_"):
                    msg_refs.append(ref_data[key])

            if not msg_refs:
                logger.warning(f"No message references found for {timestamp}")
                return None

            # Open each message and collect datasets
            datasets = []
            for msg_ref in msg_refs:
                ds = self._open_single_message(msg_ref)
                if ds is None:
                    continue

                # Get data variable names (exclude coords like latitude, longitude)
                data_var_names = [
                    v for v in ds.data_vars
                    if v not in ("latitude", "longitude")
                ]

                # If specific variables requested, skip messages that don't have them
                if variables:
                    matching = [v for v in data_var_names if v in variables]
                    if not matching:
                        ds.close()
                        continue

                # Drop conflicting scalar coordinates before merging
                conflicting_coords = [
                    "heightAboveGround", "step", "time", "valid_time",
                    "surface", "cloudBase", "meanSea", "entireAtmosphere",
                ]
                drop_coords = [
                    c for c in conflicting_coords
                    if c in ds.coords and ds[c].ndim == 0
                ]
                if drop_coords:
                    ds = ds.drop_vars(drop_coords)

                datasets.append(ds)

            if not datasets:
                logger.warning(f"No datasets could be opened for {timestamp}")
                return None

            # Merge all message datasets
            if len(datasets) == 1:
                merged = datasets[0]
            else:
                merged = xr.merge(datasets, compat="override", join="override")

            # Filter to requested variables if specified
            if variables:
                available = [v for v in variables if v in merged.data_vars]
                if available:
                    merged = merged[available]

            return merged

        except Exception as e:
            logger.error(f"Error opening dataset for {timestamp} via Kerchunk: {e}")
            return None

    def open_dataset_spatial_subset(
        self,
        timestamp: datetime,
        bbox: Tuple[float, float, float, float],
        variables: Optional[List[str]] = None,
    ) -> Optional[xr.Dataset]:
        """
        Open a single timestamp, sliced to a bounding box.

        Only the grid cells within the bbox are fetched from S3.

        Args:
            timestamp: The datetime to open.
            bbox: (lon_min, lat_min, lon_max, lat_max) in degrees.
            variables: Optional list of variable names to select.

        Returns:
            xarray Dataset sliced to bbox, or None if reference not found.
        """
        ds = self.open_dataset(timestamp, variables)
        if ds is None:
            return None

        lon_min, lat_min, lon_max, lat_max = bbox

        try:
            # Adjust longitude to -180/+180 if needed
            if "longitude" in ds.coords:
                ds = ds.assign_coords(
                    longitude=(((ds.longitude + 180) % 360) - 180)
                )

            # Slice to bounding box using latitude/longitude coords
            if "latitude" in ds.coords and "longitude" in ds.coords:
                lat = ds.latitude
                lon = ds.longitude

                if lat.ndim == 1 and lon.ndim == 1:
                    # Regular grid -- use sel with slice
                    lat_vals = lat.values
                    if lat_vals[0] > lat_vals[-1]:
                        lat_slice = slice(lat_max, lat_min)
                    else:
                        lat_slice = slice(lat_min, lat_max)

                    ds = ds.sel(
                        latitude=lat_slice,
                        longitude=slice(lon_min, lon_max),
                    )
                else:
                    # 2D coords (curvilinear grid) -- use where with mask
                    mask = (
                        (ds.latitude >= lat_min)
                        & (ds.latitude <= lat_max)
                        & (ds.longitude >= lon_min)
                        & (ds.longitude <= lon_max)
                    )
                    y_indices = mask.any(dim="x").values.nonzero()[0]
                    x_indices = mask.any(dim="y").values.nonzero()[0]
                    if len(y_indices) == 0 or len(x_indices) == 0:
                        logger.warning(f"No data within bbox {bbox} for {timestamp}")
                        return None
                    ds = ds.isel(
                        y=slice(y_indices[0], y_indices[-1] + 1),
                        x=slice(x_indices[0], x_indices[-1] + 1),
                    )

            return ds

        except Exception as e:
            logger.error(f"Error subsetting dataset for {timestamp} to bbox {bbox}: {e}")
            return ds  # Return full dataset as fallback

    def get_available_timestamps(
        self,
        start: datetime,
        end: datetime,
        freq: str = "1h",
    ) -> List[datetime]:
        """
        List timestamps that have Kerchunk references available.

        Args:
            start: Start datetime.
            end: End datetime.
            freq: Frequency to check ('1h', '6h', '1D').

        Returns:
            List of datetimes with available references.
        """
        import pandas as pd

        all_timestamps = pd.date_range(start=start, end=end, freq=freq)
        available = []

        for ts in all_timestamps:
            ts_dt = ts.to_pydatetime()
            if self.has_reference(ts_dt):
                available.append(ts_dt)

        logger.info(
            f"Found {len(available)}/{len(all_timestamps)} available references "
            f"from {start} to {end} (freq={freq})"
        )
        return available

    def get_reference_count(self) -> int:
        """Count total number of reference JSONs available."""
        if self.use_gcs:
            try:
                files = self._gcs_fs.glob(f"{self._gcs_base}/*/*.json")
                return len(files)
            except Exception as e:
                logger.error(f"Error counting GCS references: {e}")
                return 0
        else:
            if not self.refs_dir.exists():
                return 0
            count = 0
            for date_dir in self.refs_dir.iterdir():
                if date_dir.is_dir():
                    count += sum(1 for f in date_dir.glob("*.json"))
            return count


# Module-level singleton
_kerchunk_store: Optional[KerchunkStore] = None


def get_kerchunk_store(
    refs_dir: str = None,
    gcs_bucket: str = None,
    gcs_prefix: str = None,
) -> KerchunkStore:
    """Get the singleton KerchunkStore instance.

    Defaults to GCS mode (gs://smx-weather-data/kerchunk_refs/urma/).
    Pass refs_dir for local mode.
    """
    global _kerchunk_store
    if _kerchunk_store is None:
        _kerchunk_store = KerchunkStore(
            refs_dir=refs_dir,
            gcs_bucket=gcs_bucket,
            gcs_prefix=gcs_prefix,
        )
    return _kerchunk_store
