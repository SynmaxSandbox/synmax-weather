"""
Weather Data Ingestion Service

This service fetches weather data from various sources (URMA, HRRR, etc.)
and stores pre-aggregated regional statistics in PostgreSQL for fast dashboard queries.
"""

import asyncio
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Tuple
import uuid
import numpy as np
import pandas as pd
from loguru import logger
from sqlalchemy import select, and_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.data import RegionalWeatherStats, IngestionConfig, DataIngestionJob
from app.services.urma_query_engine import get_urma_query_engine


class WeatherIngestionService:
    """
    Service for ingesting weather data from various sources into PostgreSQL.
    """

    def __init__(self):
        self.urma_engine = None  # Lazy load to avoid slow startup

    def _get_urma_engine(self):
        """Lazy load the URMA query engine."""
        if self.urma_engine is None:
            self.urma_engine = get_urma_query_engine()
        return self.urma_engine

    async def ingest_urma_data(
        self,
        db: AsyncSession,
        region_ids: List[str],
        variables: List[str],
        start_date: str,
        end_date: str,
        aggregation: str = "hourly",
        job_id: Optional[uuid.UUID] = None,
    ) -> Dict[str, Any]:
        """
        Ingest URMA data for specified regions and variables.

        Args:
            db: Database session
            region_ids: List of region IDs to fetch
            variables: List of variables (e.g., ['temperature', 'wind_speed'])
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
            aggregation: Aggregation level ('hourly', 'daily')
            job_id: Optional ingestion job ID for tracking

        Returns:
            Dict with ingestion statistics
        """
        engine = self._get_urma_engine()

        # Map frontend variable names to URMA variable names
        variable_map = {
            "temperature": "temperature",
            "t2m": "temperature",
            "dewpoint": "dewpoint",
            "dpt": "dewpoint",
            "humidity": "humidity",
            "specific_humidity": "humidity",
            "u_wind": "u_wind",
            "v_wind": "v_wind",
            "wind_speed": "wind_speed",
            "wind_direction": "wind_direction",
            "wind_gust": "wind_gust",
            "pressure": "pressure",
            "surface_pressure": "pressure",
            "visibility": "visibility",
            "cloud_ceiling": "cloud_ceiling",
            "cloud_cover": "cloud_cover",
            "wave_height": "wave_height",
        }

        # Frequency mapping
        freq_map = {
            "hourly": "1H",
            "daily": "1D",
            "6hourly": "6H",
        }
        freq = freq_map.get(aggregation, "1H")

        stats = {
            "regions_processed": 0,
            "records_inserted": 0,
            "records_updated": 0,
            "errors": [],
        }

        for region_id in region_ids:
            try:
                logger.info(f"Ingesting URMA data for region {region_id}")

                # Map variables
                urma_variables = []
                for v in variables:
                    mapped = variable_map.get(v, v)
                    if mapped not in urma_variables:
                        urma_variables.append(mapped)

                # Query URMA
                df = engine.query_urma_timeseries(
                    start_date=start_date,
                    end_date=end_date,
                    region_id=region_id,
                    variables=urma_variables,
                    freq=freq,
                )

                if df.empty:
                    logger.warning(f"No data returned for region {region_id}")
                    stats["errors"].append(f"No data for {region_id}")
                    continue

                # Insert into database
                records_inserted = 0
                for _, row in df.iterrows():
                    # Prepare the record
                    stat_record = {
                        "id": uuid.uuid4(),
                        "region_id": region_id,
                        "data_source": "urma",
                        "variable": row["variable"],
                        "timestamp": row["timestamp"],
                        "aggregation": aggregation,
                        "mean": self._safe_float(row.get("mean")),
                        "median": self._safe_float(row.get("median")),
                        "variance": self._safe_float(row.get("variance")),
                        "std_dev": self._safe_float(np.sqrt(row.get("variance", 0)) if row.get("variance") else None),
                        "valid_points": int(row.get("valid_points", 0)) if row.get("valid_points") else None,
                        "total_points": int(row.get("total_points", 0)) if row.get("total_points") else None,
                        "coverage_percentage": self._safe_float(row.get("coverage_percentage")),
                        "units": str(row.get("units", "")),
                        "ingestion_job_id": job_id,
                        "created_at": datetime.utcnow(),
                    }

                    # Upsert (insert or update on conflict)
                    stmt = insert(RegionalWeatherStats).values(**stat_record)
                    stmt = stmt.on_conflict_do_update(
                        index_elements=["region_id", "data_source", "variable", "timestamp", "aggregation"],
                        set_={
                            "mean": stmt.excluded.mean,
                            "median": stmt.excluded.median,
                            "variance": stmt.excluded.variance,
                            "std_dev": stmt.excluded.std_dev,
                            "valid_points": stmt.excluded.valid_points,
                            "total_points": stmt.excluded.total_points,
                            "coverage_percentage": stmt.excluded.coverage_percentage,
                            "units": stmt.excluded.units,
                            "ingestion_job_id": stmt.excluded.ingestion_job_id,
                        },
                    )
                    await db.execute(stmt)
                    records_inserted += 1

                await db.commit()
                stats["regions_processed"] += 1
                stats["records_inserted"] += records_inserted
                logger.info(f"Inserted {records_inserted} records for region {region_id}")

            except Exception as e:
                logger.error(f"Error ingesting data for region {region_id}: {e}")
                stats["errors"].append(f"{region_id}: {str(e)}")
                await db.rollback()

        return stats

    def _safe_float(self, value) -> Optional[float]:
        """Convert value to float, handling NaN/Inf."""
        if value is None:
            return None
        try:
            f = float(value)
            if np.isnan(f) or np.isinf(f):
                return None
            return f
        except (TypeError, ValueError):
            return None

    async def ingest_urma_bulk(
        self,
        db: AsyncSession,
        region_ids: List[str],
        variables: List[str],
        start_date: str,
        end_date: str,
        freq: str = "1H",
        workers: int = 8,
        aggregation: str = "hourly",
        job_id: Optional[uuid.UUID] = None,
        commit_batch_size: int = 500,
    ) -> Dict[str, Any]:
        """
        Bulk ingest URMA data using Kerchunk + parallel timestamp processing.

        Unlike ingest_urma_data() which loops region-first, this method loops
        timestamp-first and processes all regions for each timestamp in parallel.
        This is much more efficient for large date ranges because each GRIB file
        is opened only once and all region masks are applied to it.

        Args:
            db: Database session
            region_ids: List of region IDs to fetch
            variables: List of variable names
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
            freq: Timestamp frequency ('1H', '6H', '1D')
            workers: Number of parallel workers
            aggregation: Aggregation level
            job_id: Optional job ID for tracking
            commit_batch_size: Commit to DB after this many records

        Returns:
            Dict with ingestion statistics
        """
        engine = self._get_urma_engine()

        # Map frontend variable names to engine variable names
        variable_map = {
            "temperature": "temperature",
            "t2m": "temperature",
            "dewpoint": "dewpoint",
            "dpt": "dewpoint",
            "humidity": "humidity",
            "specific_humidity": "humidity",
            "u_wind": "u_wind",
            "v_wind": "v_wind",
            "wind_speed": "wind_speed",
            "wind_direction": "wind_direction",
            "wind_gust": "wind_gust",
            "pressure": "pressure",
            "surface_pressure": "pressure",
            "visibility": "visibility",
            "cloud_ceiling": "cloud_ceiling",
            "cloud_cover": "cloud_cover",
            "wave_height": "wave_height",
            "geopotential_height": "geopotential_height",
        }

        urma_variables = []
        for v in variables:
            mapped = variable_map.get(v, v)
            if mapped not in urma_variables:
                urma_variables.append(mapped)

        # Normalize to Herbie format for the query engine
        herbie_vars = engine._normalize_variables(urma_variables)

        stats = {
            "timestamps_processed": 0,
            "timestamps_failed": 0,
            "records_inserted": 0,
            "errors": [],
        }

        # Pre-load all region geometries and compute combined bounding box
        logger.info(f"Loading geometries for {len(region_ids)} regions")
        region_data_list = []
        all_bounds = []

        for region_id in region_ids:
            region_data = engine.region_manager.get_region_by_id(region_id)
            if region_data is None:
                logger.warning(f"Region {region_id} not found, skipping")
                stats["errors"].append(f"Region not found: {region_id}")
                continue
            region_data_list.append(region_data)

            # Get bounds from geometry for combined bbox
            from shapely.geometry import shape
            geom = region_data.get("geometry")
            if isinstance(geom, dict):
                shapely_geom = shape(geom)
            else:
                shapely_geom = geom
            all_bounds.append(shapely_geom.bounds)  # (minx, miny, maxx, maxy)

        if not region_data_list:
            logger.error("No valid regions found")
            return stats

        # Compute combined bounding box with padding
        lon_min = min(b[0] for b in all_bounds) - 0.5
        lat_min = min(b[1] for b in all_bounds) - 0.5
        lon_max = max(b[2] for b in all_bounds) + 0.5
        lat_max = max(b[3] for b in all_bounds) + 0.5
        combined_bbox = (lon_min, lat_min, lon_max, lat_max)
        logger.info(f"Combined bounding box: {combined_bbox}")

        # Generate timestamps
        timestamps = pd.date_range(start=start_date, end=end_date, freq=freq)
        logger.info(f"Processing {len(timestamps)} timestamps with {workers} workers")

        start_time = time.time()

        # Process timestamps -- use ThreadPoolExecutor since Kerchunk I/O is
        # network-bound and we need to share the mask cache across workers.
        from concurrent.futures import ThreadPoolExecutor, as_completed

        try:
            from tqdm import tqdm
            progress = tqdm(total=len(timestamps), desc="Bulk ingestion", unit="ts")
        except ImportError:
            progress = None

        pending_records = []

        def process_single_timestamp(ts):
            """Process one timestamp: open dataset, apply all region masks, return stat records."""
            ts_dt = ts.to_pydatetime()
            records = []

            try:
                # Try Kerchunk first, fall back to Herbie
                ds, info_msg, err_msg = engine.fetch_urma_via_kerchunk(
                    ts_dt, herbie_vars, bbox=combined_bbox
                )

                if ds is None:
                    # Fall back to Herbie
                    ds, info_msg, err_msg = engine._fetch_urma_data(ts_dt, herbie_vars)

                if ds is None:
                    return ts_dt, records, err_msg

                # Apply each region mask and compute stats
                for region_data in region_data_list:
                    try:
                        regional_stats = engine._calculate_regional_stats(
                            ds, region_data, herbie_vars
                        )

                        region_id = region_data["id"]
                        region_name = region_data.get("name", region_id)

                        for var_name, var_stats in regional_stats.items():
                            records.append({
                                "region_id": region_id,
                                "variable": var_name,
                                "timestamp": ts_dt,
                                "mean": var_stats["mean"],
                                "median": var_stats["median"],
                                "variance": var_stats["variance"],
                                "units": var_stats["units"],
                                "valid_points": var_stats["valid_points"],
                                "total_points": var_stats["total_points"],
                                "coverage_percentage": var_stats["coverage_percentage"],
                            })

                    except Exception as e:
                        logger.debug(f"Error processing region {region_data['id']} at {ts_dt}: {e}")

                return ts_dt, records, None

            except Exception as e:
                return ts_dt, records, str(e)

        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {
                executor.submit(process_single_timestamp, ts): ts
                for ts in timestamps
            }

            for future in as_completed(futures):
                try:
                    ts_dt, records, error = future.result()

                    if error:
                        stats["timestamps_failed"] += 1
                        stats["errors"].append(f"{ts_dt}: {error}")
                    else:
                        stats["timestamps_processed"] += 1

                    pending_records.extend(records)

                    # Batch upsert when we accumulate enough records
                    if len(pending_records) >= commit_batch_size:
                        inserted = await self._batch_upsert_stats(
                            db, pending_records, aggregation, job_id
                        )
                        stats["records_inserted"] += inserted
                        pending_records = []

                except Exception as e:
                    stats["timestamps_failed"] += 1
                    stats["errors"].append(str(e))

                if progress:
                    progress.set_postfix(
                        ok=stats["timestamps_processed"],
                        fail=stats["timestamps_failed"],
                        records=stats["records_inserted"],
                    )
                    progress.update(1)

        # Flush remaining records
        if pending_records:
            inserted = await self._batch_upsert_stats(
                db, pending_records, aggregation, job_id
            )
            stats["records_inserted"] += inserted

        if progress:
            progress.close()

        elapsed = time.time() - start_time
        logger.info(
            f"Bulk ingestion completed in {elapsed:.1f}s: "
            f"{stats['timestamps_processed']} timestamps, "
            f"{stats['records_inserted']} records, "
            f"{stats['timestamps_failed']} failures"
        )

        return stats

    async def _batch_upsert_stats(
        self,
        db: AsyncSession,
        records: List[Dict[str, Any]],
        aggregation: str,
        job_id: Optional[uuid.UUID],
    ) -> int:
        """Batch upsert stat records to the database."""
        inserted = 0
        for record in records:
            try:
                stat_record = {
                    "id": uuid.uuid4(),
                    "region_id": record["region_id"],
                    "data_source": "urma",
                    "variable": record["variable"],
                    "timestamp": record["timestamp"],
                    "aggregation": aggregation,
                    "mean": self._safe_float(record.get("mean")),
                    "median": self._safe_float(record.get("median")),
                    "variance": self._safe_float(record.get("variance")),
                    "std_dev": self._safe_float(
                        np.sqrt(record["variance"]) if record.get("variance") else None
                    ),
                    "valid_points": int(record["valid_points"]) if record.get("valid_points") else None,
                    "total_points": int(record["total_points"]) if record.get("total_points") else None,
                    "coverage_percentage": self._safe_float(record.get("coverage_percentage")),
                    "units": str(record.get("units", "")),
                    "ingestion_job_id": job_id,
                    "created_at": datetime.utcnow(),
                }

                stmt = insert(RegionalWeatherStats).values(**stat_record)
                stmt = stmt.on_conflict_do_update(
                    index_elements=["region_id", "data_source", "variable", "timestamp", "aggregation"],
                    set_={
                        "mean": stmt.excluded.mean,
                        "median": stmt.excluded.median,
                        "variance": stmt.excluded.variance,
                        "std_dev": stmt.excluded.std_dev,
                        "valid_points": stmt.excluded.valid_points,
                        "total_points": stmt.excluded.total_points,
                        "coverage_percentage": stmt.excluded.coverage_percentage,
                        "units": stmt.excluded.units,
                        "ingestion_job_id": stmt.excluded.ingestion_job_id,
                    },
                )
                await db.execute(stmt)
                inserted += 1
            except Exception as e:
                logger.debug(f"Error upserting record: {e}")

        await db.commit()
        return inserted

    async def run_ingestion_config(
        self,
        db: AsyncSession,
        config_id: uuid.UUID,
    ) -> Dict[str, Any]:
        """
        Run ingestion based on a saved configuration.

        Args:
            db: Database session
            config_id: ID of the ingestion config to run

        Returns:
            Dict with ingestion statistics
        """
        # Fetch config
        result = await db.execute(
            select(IngestionConfig).where(IngestionConfig.id == config_id)
        )
        config = result.scalar_one_or_none()

        if not config:
            raise ValueError(f"Ingestion config {config_id} not found")

        # Calculate date range
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(hours=config.lookback_hours)

        # Create ingestion job
        job = DataIngestionJob(
            id=uuid.uuid4(),
            source_id=config_id,
            status="running",
            start_time=datetime.utcnow(),
        )
        db.add(job)
        await db.commit()

        try:
            # Run ingestion for each aggregation level
            total_stats = {
                "regions_processed": 0,
                "records_inserted": 0,
                "errors": [],
            }

            aggregations = config.aggregations or ["hourly"]

            for agg in aggregations:
                stats = await self.ingest_urma_data(
                    db=db,
                    region_ids=config.region_ids,
                    variables=config.variables,
                    start_date=start_date.strftime("%Y-%m-%d"),
                    end_date=end_date.strftime("%Y-%m-%d"),
                    aggregation=agg,
                    job_id=job.id,
                )
                total_stats["regions_processed"] += stats["regions_processed"]
                total_stats["records_inserted"] += stats["records_inserted"]
                total_stats["errors"].extend(stats["errors"])

            # Update job status
            job.status = "completed"
            job.end_time = datetime.utcnow()
            job.records_processed = total_stats["records_inserted"]
            job.records_failed = len(total_stats["errors"])

            # Update config
            config.last_run_at = datetime.utcnow()
            config.last_success_at = datetime.utcnow()
            config.last_error = None

            await db.commit()
            return total_stats

        except Exception as e:
            job.status = "failed"
            job.end_time = datetime.utcnow()
            job.error_message = str(e)
            config.last_run_at = datetime.utcnow()
            config.last_error = str(e)
            await db.commit()
            raise

    async def create_default_config(
        self,
        db: AsyncSession,
        name: str = "default_urma",
    ) -> IngestionConfig:
        """
        Create a default ingestion configuration for URMA data.
        """
        # Get available regions from URMA engine
        engine = self._get_urma_engine()
        all_regions = engine.get_available_regions()

        # Default to first 10 metropolitan regions
        metro_regions = [r["id"] for r in all_regions if r.get("type") == "metropolitan"][:10]

        config = IngestionConfig(
            id=uuid.uuid4(),
            name=name,
            data_source="urma",
            region_ids=metro_regions,
            variables=["temperature", "dewpoint", "wind_speed", "wind_gust", "humidity", "pressure", "visibility", "cloud_cover"],
            is_active="true",
            schedule_cron="0 * * * *",  # Every hour
            lookback_hours=48,
            aggregations=["hourly"],
        )

        db.add(config)
        await db.commit()
        return config


# Singleton instance
_ingestion_service: Optional[WeatherIngestionService] = None


def get_ingestion_service() -> WeatherIngestionService:
    """Get the singleton ingestion service instance."""
    global _ingestion_service
    if _ingestion_service is None:
        _ingestion_service = WeatherIngestionService()
    return _ingestion_service
