#!/usr/bin/env python
"""
Build Kerchunk Virtual Zarr References for URMA GRIB2 Files

Scans URMA GRIB2 files on NOAA S3 and generates Kerchunk reference JSONs
that enable lazy byte-range reads without downloading full files.

Supports writing to local disk or GCS bucket.

Usage:
    # Scan full available history to GCS
    python scripts/build_kerchunk_refs.py --start 2019-01-01 --end 2026-02-10 --gcs

    # Scan to local disk (default)
    python scripts/build_kerchunk_refs.py --start 2019-01-01 --end 2026-02-10

    # Custom GCS bucket/prefix
    python scripts/build_kerchunk_refs.py --start 2019-01-01 --end 2026-02-10 \
        --gcs --gcs-bucket smx-weather-data --gcs-prefix kerchunk_refs/urma

    # Custom parallelism
    python scripts/build_kerchunk_refs.py --start 2019-01-01 --end 2026-02-10 --gcs --workers 30

    # Dry run (count files without scanning)
    python scripts/build_kerchunk_refs.py --start 2019-01-01 --end 2026-02-10 --gcs --dry-run
"""

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import pandas as pd
from loguru import logger

# URMA S3 bucket and file pattern
URMA_BUCKET = "noaa-urma-pds"
URMA_FILE_PATTERN = "urma2p5.{date}/urma2p5.t{hour}z.2dvaranl_ndfd.grb2_wexp"

# Default output locations
DEFAULT_REFS_DIR = Path(__file__).parent.parent / "data" / "kerchunk_refs" / "urma"
DEFAULT_GCS_BUCKET = "smx-weather-data"
DEFAULT_GCS_PREFIX = "kerchunk_refs/urma"


def build_s3_url(timestamp: datetime) -> str:
    """Build the S3 URL for a URMA GRIB2 file at a given timestamp."""
    date_str = timestamp.strftime("%Y%m%d")
    hour_str = timestamp.strftime("%H")
    key = URMA_FILE_PATTERN.format(date=date_str, hour=hour_str)
    return f"s3://{URMA_BUCKET}/{key}"


def gcs_ref_path(timestamp: datetime) -> str:
    """Get the GCS object suffix for a reference JSON (no bucket/prefix)."""
    return f"{timestamp.strftime('%Y%m%d')}/{timestamp.strftime('%H')}.json"


def ref_output_path(refs_dir: Path, timestamp: datetime) -> Path:
    """Get the local output path for a reference JSON."""
    date_dir = refs_dir / timestamp.strftime("%Y%m%d")
    return date_dir / f"{timestamp.strftime('%H')}.json"


def scan_single_file_gcs(s3_url: str, gcs_path: str, gcs_fs) -> dict:
    """
    Scan a single GRIB2 file on S3 and write the Kerchunk reference JSON to GCS.

    Returns a dict with status info.
    """
    import s3fs
    from kerchunk.grib2 import scan_grib

    result = {
        "url": s3_url,
        "output": gcs_path,
        "status": "skipped",
        "error": None,
    }

    # Skip if reference already exists on GCS (idempotent)
    if gcs_fs.exists(gcs_path):
        result["status"] = "exists"
        return result

    try:
        # Initialize S3 filesystem (anonymous access for public NOAA data)
        s3 = s3fs.S3FileSystem(anon=True)

        # Check if file exists on S3 before scanning
        if not s3.exists(s3_url):
            result["status"] = "not_found"
            return result

        # Scan the GRIB2 file -- reads only headers, ~few KB per file
        refs_list = scan_grib(
            s3_url,
            storage_options={"anon": True},
        )

        if not refs_list:
            result["status"] = "empty"
            return result

        combined_refs = {
            "version": 1,
            "refs": {},
            "source": s3_url,
            "messages": len(refs_list),
        }

        for i, msg_ref in enumerate(refs_list):
            if "refs" in msg_ref:
                for key, value in msg_ref["refs"].items():
                    combined_refs["refs"][f"msg{i}/{key}"] = value
            combined_refs[f"message_{i}"] = msg_ref

        # Write to GCS
        with gcs_fs.open(gcs_path, "w") as f:
            json.dump(combined_refs, f)

        result["status"] = "created"
        result["messages"] = len(refs_list)
        return result

    except Exception as e:
        result["status"] = "error"
        result["error"] = str(e)
        return result


def scan_single_file_local(s3_url: str, output_path: Path) -> dict:
    """
    Scan a single GRIB2 file on S3 and write the Kerchunk reference JSON locally.

    Returns a dict with status info.
    """
    import s3fs
    from kerchunk.grib2 import scan_grib

    result = {
        "url": s3_url,
        "output": str(output_path),
        "status": "skipped",
        "error": None,
    }

    # Skip if reference already exists (idempotent)
    if output_path.exists():
        result["status"] = "exists"
        return result

    try:
        s3 = s3fs.S3FileSystem(anon=True)

        if not s3.exists(s3_url):
            result["status"] = "not_found"
            return result

        refs_list = scan_grib(
            s3_url,
            storage_options={"anon": True},
        )

        if not refs_list:
            result["status"] = "empty"
            return result

        combined_refs = {
            "version": 1,
            "refs": {},
            "source": s3_url,
            "messages": len(refs_list),
        }

        for i, msg_ref in enumerate(refs_list):
            if "refs" in msg_ref:
                for key, value in msg_ref["refs"].items():
                    combined_refs["refs"][f"msg{i}/{key}"] = value
            combined_refs[f"message_{i}"] = msg_ref

        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, "w") as f:
            json.dump(combined_refs, f)

        result["status"] = "created"
        result["messages"] = len(refs_list)
        return result

    except Exception as e:
        result["status"] = "error"
        result["error"] = str(e)
        return result


def generate_timestamps(start: datetime, end: datetime) -> list:
    """Generate hourly timestamps between start and end."""
    timestamps = pd.date_range(start=start, end=end, freq="1h")
    return [ts.to_pydatetime() for ts in timestamps]


def main():
    parser = argparse.ArgumentParser(
        description="Build Kerchunk references for URMA GRIB2 files on NOAA S3"
    )
    parser.add_argument(
        "--start",
        type=str,
        required=True,
        help="Start date (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--end",
        type=str,
        required=True,
        help="End date (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=20,
        help="Number of parallel workers (default: 20)",
    )
    parser.add_argument(
        "--gcs",
        action="store_true",
        help="Write references to GCS instead of local disk",
    )
    parser.add_argument(
        "--gcs-bucket",
        type=str,
        default=DEFAULT_GCS_BUCKET,
        help=f"GCS bucket name (default: {DEFAULT_GCS_BUCKET})",
    )
    parser.add_argument(
        "--gcs-prefix",
        type=str,
        default=DEFAULT_GCS_PREFIX,
        help=f"GCS prefix within bucket (default: {DEFAULT_GCS_PREFIX})",
    )
    parser.add_argument(
        "--refs-dir",
        type=str,
        default=str(DEFAULT_REFS_DIR),
        help=f"Local output directory for reference JSONs (default: {DEFAULT_REFS_DIR})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Count files without scanning",
    )

    args = parser.parse_args()

    # Configure logging
    logger.remove()
    logger.add(sys.stderr, level="INFO", format="{time:HH:mm:ss} | {level} | {message}")

    start_date = datetime.strptime(args.start, "%Y-%m-%d")
    end_date = datetime.strptime(args.end, "%Y-%m-%d")
    use_gcs = args.gcs

    # Generate all timestamps
    timestamps = generate_timestamps(start_date, end_date)
    logger.info(f"Date range: {args.start} to {args.end}")
    logger.info(f"Total timestamps to scan: {len(timestamps)}")

    if use_gcs:
        import gcsfs
        gcs = gcsfs.GCSFileSystem()
        gcs_base = f"{args.gcs_bucket}/{args.gcs_prefix}"
        logger.info(f"Output: gs://{gcs_base}/")

        if args.dry_run:
            existing = 0
            for ts in timestamps:
                gcs_path = f"{gcs_base}/{gcs_ref_path(ts)}"
                if gcs.exists(gcs_path):
                    existing += 1
            logger.info(f"Existing references: {existing}")
            logger.info(f"Remaining to scan: {len(timestamps) - existing}")
            return

        # Build task list
        tasks = []
        for ts in timestamps:
            s3_url = build_s3_url(ts)
            gcs_path = f"{gcs_base}/{gcs_ref_path(ts)}"
            tasks.append((s3_url, gcs_path, ts))

        # Count existing (sample-based for speed on large ranges)
        if len(timestamps) > 1000:
            import random
            sample = random.sample(tasks, min(200, len(tasks)))
            sample_exists = sum(1 for _, gcs_path, _ in sample if gcs.exists(gcs_path))
            estimated_existing = int(sample_exists / len(sample) * len(tasks))
            logger.info(f"Estimated existing references: ~{estimated_existing} (sampled {len(sample)})")
            logger.info(f"Estimated remaining: ~{len(tasks) - estimated_existing}")
        else:
            existing_count = sum(1 for _, gcs_path, _ in tasks if gcs.exists(gcs_path))
            logger.info(f"Existing references: {existing_count}, remaining: {len(tasks) - existing_count}")

    else:
        refs_dir = Path(args.refs_dir)
        logger.info(f"Output: {refs_dir}")

        if args.dry_run:
            existing = sum(1 for ts in timestamps if ref_output_path(refs_dir, ts).exists())
            logger.info(f"Existing references: {existing}")
            logger.info(f"Remaining to scan: {len(timestamps) - existing}")
            return

        refs_dir.mkdir(parents=True, exist_ok=True)

        tasks = []
        for ts in timestamps:
            s3_url = build_s3_url(ts)
            output = ref_output_path(refs_dir, ts)
            tasks.append((s3_url, output, ts))

        existing_count = sum(1 for _, output, _ in tasks if output.exists())
        remaining = len(tasks) - existing_count
        logger.info(f"Existing references: {existing_count}, remaining: {remaining}")

        if remaining == 0:
            logger.info("All references already exist. Nothing to do.")
            return

    # Process with thread pool and progress bar
    try:
        from tqdm import tqdm
    except ImportError:
        tqdm = None

    start_time = time.time()
    stats = {"created": 0, "exists": 0, "not_found": 0, "error": 0, "empty": 0}

    progress = tqdm(total=len(tasks), desc="Scanning GRIB files", unit="file") if tqdm else None

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {}
        for task_args in tasks:
            s3_url, output_target, ts = task_args
            if use_gcs:
                future = executor.submit(scan_single_file_gcs, s3_url, output_target, gcs)
            else:
                future = executor.submit(scan_single_file_local, s3_url, output_target)
            futures[future] = ts

        for future in as_completed(futures):
            ts = futures[future]
            try:
                result = future.result()
                status = result["status"]
                stats[status] = stats.get(status, 0) + 1

                if result["error"]:
                    logger.debug(f"Error for {ts}: {result['error']}")

            except Exception as e:
                stats["error"] += 1
                logger.error(f"Exception for {ts}: {e}")

            if progress:
                progress.set_postfix(
                    created=stats["created"],
                    exists=stats["exists"],
                    errors=stats["error"],
                    notfound=stats["not_found"],
                )
                progress.update(1)

    if progress:
        progress.close()

    elapsed = time.time() - start_time
    logger.info(f"Scan completed in {elapsed:.1f}s")
    logger.info(f"Results: {json.dumps(stats, indent=2)}")
    logger.info(f"Rate: {len(tasks) / elapsed:.1f} files/sec")


if __name__ == "__main__":
    main()
