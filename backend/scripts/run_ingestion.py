#!/usr/bin/env python
"""
CLI script to run weather data ingestion.

Usage:
    # Ingest last 24 hours for specific regions
    python scripts/run_ingestion.py --regions metro_1,metro_2 --variables temperature,humidity --hours 24

    # Ingest with default config (all metros, 48 hours)
    python scripts/run_ingestion.py --default

    # Ingest specific date range
    python scripts/run_ingestion.py --regions metro_1 --start 2026-01-01 --end 2026-01-31

    # Bulk ingestion with Kerchunk (timestamp-first, parallelized)
    python scripts/run_ingestion.py --default --bulk --all-variables --start 2026-02-01 --end 2026-02-05

    # Full history bulk ingestion
    python scripts/run_ingestion.py --default --bulk --all-variables \
        --start 2011-01-01 --end 2026-02-10 --freq 1H --workers 8
"""

import asyncio
import argparse
import sys
from datetime import datetime, timedelta
from loguru import logger

sys.path.insert(0, ".")

from app.core.database import db
from app.services.ingestion import get_ingestion_service

# All 14 URMA variables
ALL_VARIABLES = [
    "temperature",
    "dewpoint",
    "humidity",
    "u_wind",
    "v_wind",
    "wind_speed",
    "wind_direction",
    "wind_gust",
    "pressure",
    "visibility",
    "cloud_ceiling",
    "cloud_cover",
    "wave_height",
    "geopotential_height",
]


async def run_ingestion(args):
    """Run the ingestion based on CLI arguments."""

    # Initialize database
    await db.init()

    service = get_ingestion_service()

    try:
        async for session in db.session():
            if args.default:
                # Use default regions and variables
                logger.info("Running ingestion with default configuration")

                # Get all metropolitan regions
                engine = service._get_urma_engine()
                all_regions = engine.get_available_regions()
                metro_regions = [r["id"] for r in all_regions if r.get("type") == "metropolitan"]

                region_ids = metro_regions

                if args.all_variables:
                    variables = ALL_VARIABLES
                else:
                    variables = ["temperature", "dewpoint", "wind_speed", "wind_gust", "humidity", "pressure", "visibility", "cloud_cover"]
            else:
                region_ids = args.regions.split(",") if args.regions else ["metro_1"]

                if args.all_variables:
                    variables = ALL_VARIABLES
                else:
                    variables = args.variables.split(",") if args.variables else ["temperature"]

            # Calculate date range
            if args.start and args.end:
                start_date = args.start
                end_date = args.end
            else:
                hours = args.hours or 24
                end_date = datetime.utcnow().strftime("%Y-%m-%d")
                start_date = (datetime.utcnow() - timedelta(hours=hours)).strftime("%Y-%m-%d")

            logger.info(f"Ingestion parameters:")
            logger.info(f"  Regions: {region_ids}")
            logger.info(f"  Variables: {variables}")
            logger.info(f"  Date range: {start_date} to {end_date}")
            logger.info(f"  Mode: {'bulk (Kerchunk)' if args.bulk else 'standard (region-first)'}")
            logger.info(f"  Aggregation: {args.aggregation}")

            if args.bulk:
                logger.info(f"  Frequency: {args.freq}")
                logger.info(f"  Workers: {args.workers}")

                stats = await service.ingest_urma_bulk(
                    db=session,
                    region_ids=region_ids,
                    variables=variables,
                    start_date=start_date,
                    end_date=end_date,
                    freq=args.freq,
                    workers=args.workers,
                    aggregation=args.aggregation,
                )

                logger.info(f"\nBulk ingestion completed!")
                logger.info(f"  Timestamps processed: {stats['timestamps_processed']}")
                logger.info(f"  Timestamps failed: {stats['timestamps_failed']}")
                logger.info(f"  Records inserted: {stats['records_inserted']}")
            else:
                # Standard region-first ingestion
                stats = await service.ingest_urma_data(
                    db=session,
                    region_ids=region_ids,
                    variables=variables,
                    start_date=start_date,
                    end_date=end_date,
                    aggregation=args.aggregation,
                )

                logger.info(f"\nIngestion completed!")
                logger.info(f"  Regions processed: {stats['regions_processed']}")
                logger.info(f"  Records inserted: {stats['records_inserted']}")

            if stats.get("errors"):
                logger.warning(f"  Errors: {len(stats['errors'])}")
                for error in stats["errors"][:20]:  # Show first 20 errors
                    logger.warning(f"    - {error}")
                if len(stats["errors"]) > 20:
                    logger.warning(f"    ... and {len(stats['errors']) - 20} more errors")

    finally:
        await db.close()


def main():
    parser = argparse.ArgumentParser(description="Run weather data ingestion")

    parser.add_argument(
        "--default",
        action="store_true",
        help="Use default configuration (all metros, standard variables, 48 hours)",
    )
    parser.add_argument(
        "--regions",
        type=str,
        help="Comma-separated list of region IDs (e.g., metro_1,metro_2)",
    )
    parser.add_argument(
        "--variables",
        type=str,
        help="Comma-separated list of variables (e.g., temperature,humidity)",
    )
    parser.add_argument(
        "--all-variables",
        action="store_true",
        help="Use all 14 URMA variables",
    )
    parser.add_argument(
        "--hours",
        type=int,
        default=24,
        help="Number of hours to look back (default: 24)",
    )
    parser.add_argument(
        "--start",
        type=str,
        help="Start date (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--end",
        type=str,
        help="End date (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--aggregation",
        type=str,
        default="hourly",
        choices=["hourly", "daily"],
        help="Aggregation level (default: hourly)",
    )

    # Bulk ingestion flags
    parser.add_argument(
        "--bulk",
        action="store_true",
        help="Use timestamp-first bulk ingestion with Kerchunk (faster for large ranges)",
    )
    parser.add_argument(
        "--freq",
        type=str,
        default="1H",
        choices=["1H", "6H", "1D"],
        help="Timestamp frequency for bulk ingestion (default: 1H)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=8,
        help="Number of parallel workers for bulk ingestion (default: 8)",
    )

    args = parser.parse_args()

    # Configure logging
    logger.remove()
    logger.add(sys.stderr, level="INFO", format="{time:HH:mm:ss} | {level} | {message}")

    asyncio.run(run_ingestion(args))


if __name__ == "__main__":
    main()
