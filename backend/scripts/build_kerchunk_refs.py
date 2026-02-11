#!/usr/bin/env python
"""
Build Kerchunk Virtual Zarr References for URMA GRIB2 Files

Scans URMA GRIB2 files on NOAA S3 and generates Kerchunk reference JSONs
that enable lazy byte-range reads without downloading full files.

Usage:
    # Scan full history (~131K files)
    python scripts/build_kerchunk_refs.py --start 2011-01-01 --end 2026-02-10

    # Scan a specific date range (incremental updates)
    python scripts/build_kerchunk_refs.py --start 2026-02-01 --end 2026-02-10

    # Custom parallelism
    python scripts/build_kerchunk_refs.py --start 2011-01-01 --end 2026-02-10 --workers 30

    # Dry run (count files without scanning)
    python scripts/build_kerchunk_refs.py --start 2026-02-01 --end 2026-02-10 --dry-run
"""

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
from loguru import logger

# URMA S3 bucket and file pattern
URMA_BUCKET = "noaa-urma-pds"
URMA_FILE_PATTERN = "urma2p5.{date}/urma2p5.t{hour}z.2dvaranl_ndfd.grb2_wexp"

# Default output directory
DEFAULT_REFS_DIR = Path(__file__).parent.parent / "data" / "kerchunk_refs" / "urma"


def build_s3_url(timestamp: datetime) -> str:
    """Build the S3 URL for a URMA GRIB2 file at a given timestamp."""
    date_str = timestamp.strftime("%Y%m%d")
    hour_str = timestamp.strftime("%H")
    key = URMA_FILE_PATTERN.format(date=date_str, hour=hour_str)
    return f"s3://{URMA_BUCKET}/{key}"


def ref_output_path(refs_dir: Path, timestamp: datetime) -> Path:
    """Get the local output path for a reference JSON."""
    date_dir = refs_dir / timestamp.strftime("%Y%m%d")
    return date_dir / f"{timestamp.strftime('%H')}.json"


def scan_single_file(s3_url: str, output_path: Path) -> dict:
    """
    Scan a single GRIB2 file on S3 and write the Kerchunk reference JSON.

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

        # scan_grib returns a list of reference dicts (one per GRIB message).
        # Combine them into a single reference dict for the whole file.
        # Each element is a valid Kerchunk reference for one message/variable.
        # We store all of them so the consumer can pick the variables it needs.
        combined_refs = {
            "version": 1,
            "refs": {},
            "source": s3_url,
            "messages": len(refs_list),
        }

        # Merge all message references
        for i, msg_ref in enumerate(refs_list):
            # Each msg_ref has a 'refs' dict and metadata
            if "refs" in msg_ref:
                # Prefix keys with message index to avoid collisions
                for key, value in msg_ref["refs"].items():
                    combined_refs["refs"][f"msg{i}/{key}"] = value
            # Also store the individual message references for direct use
            combined_refs[f"message_{i}"] = msg_ref

        # Ensure output directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Write reference JSON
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
        "--refs-dir",
        type=str,
        default=str(DEFAULT_REFS_DIR),
        help=f"Output directory for reference JSONs (default: {DEFAULT_REFS_DIR})",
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
    refs_dir = Path(args.refs_dir)

    # Generate all timestamps
    timestamps = generate_timestamps(start_date, end_date)
    logger.info(f"Date range: {args.start} to {args.end}")
    logger.info(f"Total timestamps to scan: {len(timestamps)}")
    logger.info(f"Output directory: {refs_dir}")

    if args.dry_run:
        # Count how many already have references
        existing = sum(1 for ts in timestamps if ref_output_path(refs_dir, ts).exists())
        logger.info(f"Existing references: {existing}")
        logger.info(f"Remaining to scan: {len(timestamps) - existing}")
        return

    # Ensure output directory exists
    refs_dir.mkdir(parents=True, exist_ok=True)

    # Build list of (s3_url, output_path) pairs
    tasks = []
    for ts in timestamps:
        s3_url = build_s3_url(ts)
        output = ref_output_path(refs_dir, ts)
        tasks.append((s3_url, output, ts))

    # Count existing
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
        for s3_url, output, ts in tasks:
            future = executor.submit(scan_single_file, s3_url, output)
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
