#!/usr/bin/env python
"""
Build Kerchunk Virtual Zarr References for GFS GRIB2 Files

Scans GFS 0.25-degree GRIB2 files on NOAA S3 and generates Kerchunk reference
JSONs for benchmarking forecast hours.

Only scans the forecast hours needed for verification against URMA:
F000 (analysis), F006, F012, F024, F048, F072, F096, F120.

Usage:
    # Scan full archive to GCS
    python scripts/build_kerchunk_refs_gfs.py --start 2021-01-01 --end 2026-02-10 --gcs

    # Scan a specific date range
    python scripts/build_kerchunk_refs_gfs.py --start 2026-01-01 --end 2026-02-10 --gcs

    # Include all hourly forecast steps (F000-F120)
    python scripts/build_kerchunk_refs_gfs.py --start 2026-01-01 --end 2026-02-10 --gcs --all-hours

    # Dry run
    python scripts/build_kerchunk_refs_gfs.py --start 2026-01-01 --end 2026-02-10 --gcs --dry-run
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

# GFS S3 bucket and file pattern
GFS_BUCKET = "noaa-gfs-bdp-pds"
GFS_FILE_PATTERN = "gfs.{date}/{cycle}/atmos/gfs.t{cycle}z.pgrb2.0p25.f{fhour}"

# Initialization cycles (4 per day)
CYCLES = ["00", "06", "12", "18"]

# Key forecast hours for benchmarking (matching URMA verification times)
BENCHMARK_FHOURS = ["000", "006", "012", "024", "048", "072", "096", "120"]

# All hourly forecast hours through F120
ALL_HOURLY_FHOURS = [f"{h:03d}" for h in range(0, 121)]

# Default output locations
DEFAULT_GCS_BUCKET = "smx-weather-data"
DEFAULT_GCS_PREFIX = "kerchunk_refs/gfs"


def build_s3_url(date_str: str, cycle: str, fhour: str) -> str:
    """Build the S3 URL for a GFS GRIB2 file."""
    key = GFS_FILE_PATTERN.format(date=date_str, cycle=cycle, fhour=fhour)
    return f"s3://{GFS_BUCKET}/{key}"


def gcs_ref_path(date_str: str, cycle: str, fhour: str) -> str:
    """Get the GCS object suffix for a reference JSON."""
    return f"{date_str}/{cycle}/f{fhour}.json"


def scan_single_file(s3_url: str, gcs_path: str, gcs_fs) -> dict:
    """Scan a single GRIB2 file on S3 and write Kerchunk reference JSON to GCS."""
    import s3fs
    from kerchunk.grib2 import scan_grib

    result = {
        "url": s3_url,
        "output": gcs_path,
        "status": "skipped",
        "error": None,
    }

    if gcs_fs.exists(gcs_path):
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

        with gcs_fs.open(gcs_path, "w") as f:
            json.dump(combined_refs, f)

        result["status"] = "created"
        result["messages"] = len(refs_list)
        return result

    except Exception as e:
        result["status"] = "error"
        result["error"] = str(e)
        return result


def main():
    parser = argparse.ArgumentParser(
        description="Build Kerchunk references for GFS GRIB2 files on NOAA S3"
    )
    parser.add_argument("--start", type=str, required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", type=str, required=True, help="End date (YYYY-MM-DD)")
    parser.add_argument("--workers", type=int, default=20, help="Parallel workers (default: 20)")
    parser.add_argument("--gcs", action="store_true", help="Write to GCS")
    parser.add_argument("--gcs-bucket", type=str, default=DEFAULT_GCS_BUCKET)
    parser.add_argument("--gcs-prefix", type=str, default=DEFAULT_GCS_PREFIX)
    parser.add_argument("--all-hours", action="store_true",
                        help="Scan all hourly F000-F120 instead of just benchmark hours")
    parser.add_argument("--dry-run", action="store_true", help="Count files without scanning")

    args = parser.parse_args()

    logger.remove()
    logger.add(sys.stderr, level="INFO", format="{time:HH:mm:ss} | {level} | {message}")

    start_date = datetime.strptime(args.start, "%Y-%m-%d")
    end_date = datetime.strptime(args.end, "%Y-%m-%d")
    fhours = ALL_HOURLY_FHOURS if args.all_hours else BENCHMARK_FHOURS

    # Generate all dates
    dates = pd.date_range(start=start_date, end=end_date, freq="1D")

    # Build task list: (date, cycle, fhour)
    all_tasks = []
    for dt in dates:
        date_str = dt.strftime("%Y%m%d")
        for cycle in CYCLES:
            for fhour in fhours:
                all_tasks.append((date_str, cycle, fhour))

    logger.info(f"Date range: {args.start} to {args.end}")
    logger.info(f"Forecast hours: {', '.join(fhours)}")
    logger.info(f"Total files to scan: {len(all_tasks)} ({len(dates)} days x {len(CYCLES)} cycles x {len(fhours)} fhours)")

    if not args.gcs:
        logger.error("GFS refs are only supported with --gcs flag (too many files for local)")
        return

    import gcsfs
    gcs = gcsfs.GCSFileSystem()
    gcs_base = f"{args.gcs_bucket}/{args.gcs_prefix}"
    logger.info(f"Output: gs://{gcs_base}/")

    if args.dry_run:
        import random
        sample = random.sample(all_tasks, min(200, len(all_tasks)))
        sample_exists = sum(
            1 for date_str, cycle, fhour in sample
            if gcs.exists(f"{gcs_base}/{gcs_ref_path(date_str, cycle, fhour)}")
        )
        estimated_existing = int(sample_exists / len(sample) * len(all_tasks))
        logger.info(f"Estimated existing: ~{estimated_existing}")
        logger.info(f"Estimated remaining: ~{len(all_tasks) - estimated_existing}")
        return

    # Build scan tasks
    tasks = []
    for date_str, cycle, fhour in all_tasks:
        s3_url = build_s3_url(date_str, cycle, fhour)
        gcs_path = f"{gcs_base}/{gcs_ref_path(date_str, cycle, fhour)}"
        tasks.append((s3_url, gcs_path, date_str, cycle, fhour))

    try:
        from tqdm import tqdm
    except ImportError:
        tqdm = None

    start_time = time.time()
    stats = {"created": 0, "exists": 0, "not_found": 0, "error": 0, "empty": 0}
    progress = tqdm(total=len(tasks), desc="Scanning GFS GRIB files", unit="file") if tqdm else None

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {}
        for s3_url, gcs_path, date_str, cycle, fhour in tasks:
            future = executor.submit(scan_single_file, s3_url, gcs_path, gcs)
            futures[future] = f"{date_str}/{cycle}/f{fhour}"

        for future in as_completed(futures):
            label = futures[future]
            try:
                result = future.result()
                status = result["status"]
                stats[status] = stats.get(status, 0) + 1
                if result["error"]:
                    logger.debug(f"Error for {label}: {result['error']}")
            except Exception as e:
                stats["error"] += 1
                logger.error(f"Exception for {label}: {e}")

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
