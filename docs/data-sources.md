# Weather Data Sources

Reference guide for all datasets used or planned for the SynMax Weather benchmarking platform.

## Status Key

| Status | Meaning |
|--------|---------|
| **Active** | Currently ingesting / kerchunk scanning underway |
| **Planned** | Next to implement |
| **Future** | On the roadmap, lower priority |

---

## Analysis / Reanalysis (Ground Truth)

These are "what actually happened" datasets used to score forecast accuracy.

### URMA — UnRestricted Mesoscale Analysis `Active`

| Field | Details |
|-------|---------|
| **Purpose** | Time-lagged surface analysis with late-arriving observations. Primary CONUS ground truth. |
| **Format** | GRIB2 |
| **Cloud Source** | `s3://noaa-urma-pds` (us-east-1, anonymous) |
| **Archive Range** | ~2019-01 to present |
| **Resolution** | 2.5 km CONUS (NDFD grid) |
| **Temporal** | Hourly |
| **Domain** | CONUS, Alaska, Hawaii, PR, Guam |
| **Access Strategy** | Kerchunk `scan_grib()` → virtual Zarr references |
| **Herbie** | `Herbie(model='urma', product='anl')` |
| **Volume** | ~2-3 TB/year |

**Current status:** Kerchunk reference scan running for 2019-01-01 to 2026-02-10 (~62K hourly files). References stored at `backend/data/kerchunk_refs/urma/{YYYYMMDD}/{HH}.json`. Ingestion pipeline in `backend/app/services/ingestion.py` computes regional stats and stores in PostgreSQL.

**Note:** The AWS archive only goes back to ~2019. Pre-2019 data would require NCEI NDGD RTMA archive as a fallback (not yet implemented).

### RTMA — Real-Time Mesoscale Analysis `Planned`

| Field | Details |
|-------|---------|
| **Purpose** | Near-real-time surface analysis (~1h latency). Same grid as URMA but fewer late-arriving obs. |
| **Format** | GRIB2 |
| **Cloud Source** | `s3://noaa-rtma-pds` (us-east-1, anonymous) |
| **Archive Range** | ~2019-01 to present |
| **Resolution** | 2.5 km CONUS |
| **Temporal** | Hourly |
| **Domain** | CONUS, Alaska, Hawaii, PR, Guam |
| **Access Strategy** | Kerchunk — identical pipeline to URMA |
| **Herbie** | `Herbie(model='rtma', product='anl')` |
| **Volume** | ~2-3 TB/year |

**Use case:** Operational real-time dashboards. URMA is preferred for retrospective accuracy scoring since it ingests more observations.

### ERA5 — ECMWF Reanalysis v5 `Planned`

| Field | Details |
|-------|---------|
| **Purpose** | Global reanalysis back to 1940. Gold standard for global weather verification and AI model training. |
| **Format** | Cloud-native Zarr (ARCO-ERA5) |
| **Cloud Source** | `gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3` (Google Cloud) |
| **Archive Range** | 1959 to present (~3 month lag) |
| **Resolution** | 0.25 deg (~31 km) global, 37 pressure levels |
| **Temporal** | Hourly |
| **Domain** | Global |
| **Access Strategy** | Direct `xr.open_zarr()` — no kerchunk needed |
| **Herbie** | Not supported; use xarray directly |
| **Volume** | ~60 TB total (1959-2023) |

**Note:** Also available via WeatherBench2 at `gs://weatherbench2/datasets/era5/`. The AWS copy (`s3://era5-pds`) is legacy NetCDF and no longer maintained.

---

## Forecast Models (To Benchmark)

NWP model forecasts that we compare against ground truth.

### HRRR — High-Resolution Rapid Refresh `Planned`

| Field | Details |
|-------|---------|
| **Purpose** | Convection-allowing, rapidly-updated CONUS forecast. Best short-range model for energy trading. |
| **Format** | GRIB2 (archive) + cloud-native Zarr |
| **Cloud Source** | `s3://hrrrzarr` (Zarr, preferred) / `s3://noaa-hrrr-bdp-pds` (GRIB2 archive) |
| **Archive Range** | 2014-09 to present |
| **Resolution** | 3 km CONUS |
| **Temporal** | Hourly cycles, forecasts to 18h (48h at 00Z/12Z) |
| **Domain** | CONUS |
| **Access Strategy** | Direct `xr.open_zarr()` on `hrrrzarr` — no kerchunk needed |
| **Herbie** | `Herbie(model='hrrr', product='sfc')` |
| **Volume** | ~50-80 TB/year (all products) |

**Notes:**
- Also has a 15-minute subhourly product (`subh`) for surface precip and reflectivity.
- NOAA plans to replace HRRR with RRFS (Rapid Refresh Forecast System) operationally in 2026. Prototype data at `s3://noaa-rrfs-pds`.

### GFS — Global Forecast System `Planned`

| Field | Details |
|-------|---------|
| **Purpose** | Primary US global deterministic forecast model. Medium-range (0-16 day). |
| **Format** | GRIB2 |
| **Cloud Source** | `s3://noaa-gfs-bdp-pds` (archive) / `s3://noaa-gfs-pds` (rolling 4 weeks) |
| **Archive Range** | ~2021 to present |
| **Resolution** | 0.25 deg (~28 km) global |
| **Temporal** | 4 cycles/day, hourly forecasts to F120, 3-hourly to F384 |
| **Domain** | Global |
| **Access Strategy** | Kerchunk `scan_grib()` or Herbie |
| **Herbie** | `Herbie(model='gfs', product='pgrb2.0p25')` |
| **Volume** | ~30-50 TB/year |

### NBM — National Blend of Models `Planned`

| Field | Details |
|-------|---------|
| **Purpose** | Post-processed, bias-corrected blend of multiple NWP models. NOAA's official calibrated forecast. |
| **Format** | GRIB2 + COG (Cloud Optimized GeoTIFF) |
| **Cloud Source** | `s3://noaa-nbm-grib2-pds` (GRIB2) / `s3://noaa-nbm-pds` (COG) |
| **Archive Range** | Recent (rolling) |
| **Resolution** | 2.5 km CONUS (NDFD grid) |
| **Temporal** | Hourly cycles, forecasts to 264h |
| **Domain** | CONUS, Alaska, Hawaii, PR, Guam |
| **Access Strategy** | Kerchunk for GRIB2, rioxarray for COG |
| **Herbie** | `Herbie(model='nbm', product='co')` |
| **Volume** | ~5-10 TB/year |

**Note:** NBM is what many energy traders use as a baseline. Benchmarking AI models against NBM (not just raw NWP) shows whether AI adds value over post-processed guidance.

### ECMWF IFS — Integrated Forecasting System `Planned`

| Field | Details |
|-------|---------|
| **Purpose** | World's best global NWP model. Full-resolution open data since Oct 2025. |
| **Format** | GRIB2 |
| **Cloud Source** | `https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com` (AWS) |
| **Archive Range** | Rolling ~3 days only (must capture and archive ourselves) |
| **Resolution** | 0.25 deg (~9 km) global |
| **Temporal** | 2 cycles/day (00Z, 12Z), 6-hourly forecasts to 10-15 days |
| **Domain** | Global |
| **Access Strategy** | Daily capture pipeline via Herbie → store to GCS/local |
| **Herbie** | `Herbie(model='ecmwf', product='oper')` |
| **Volume** | ~50-100 GB/day |

**Challenge:** No deep archive — ECMWF only keeps ~3 days of rolling data. Requires a daily cron job to capture forecasts before they roll off. Historical IFS forecasts available through ECMWF's TIGGE archive via CDS (registration required, not cloud-native).

### GEFS — Global Ensemble Forecast System `Future`

| Field | Details |
|-------|---------|
| **Purpose** | Ensemble version of GFS (30 members + control). Probabilistic forecasts and uncertainty. |
| **Format** | GRIB2 |
| **Cloud Source** | `s3://noaa-gefs-pds` (operational) / `s3://noaa-gefs-retrospective` (reforecasts 2000-2019) |
| **Archive Range** | Operational: recent. Reforecasts: 2000-2019 |
| **Resolution** | 0.25 deg (Days 0-10), 0.5 deg (Days 10-16) |
| **Temporal** | 4 cycles/day, 6-hourly to 384h |
| **Domain** | Global |
| **Access Strategy** | Kerchunk or Herbie. Start with control run + ensemble mean. |
| **Herbie** | `Herbie(model='gefs', product='atmos.5', member=1)` |
| **Volume** | ~100+ TB/year (all members) |

### CFS — Climate Forecast System v2 `Future`

| Field | Details |
|-------|---------|
| **Purpose** | Coupled atmosphere-ocean model for seasonal-to-subseasonal (S2S) forecasts. 9-month outlooks. |
| **Format** | GRIB2 |
| **Cloud Source** | `s3://noaa-cfs-pds` |
| **Archive Range** | Recent operational forecasts |
| **Resolution** | 0.5 deg (~56 km) global |
| **Temporal** | 4 cycles/day, hourly/6-hourly to 9 months |
| **Domain** | Global |
| **Access Strategy** | Kerchunk or Herbie |
| **Herbie** | `Herbie(model='cfs')` |
| **Volume** | ~20-30 TB/year |

**Note:** Relevant only if SynMax needs seasonal outlooks for energy demand (winter heating, summer cooling).

### RRFS — Rapid Refresh Forecast System `Future`

| Field | Details |
|-------|---------|
| **Purpose** | Next-gen replacement for HRRR and NAM. Ensemble-based, convection-allowing. |
| **Format** | GRIB2 |
| **Cloud Source** | `s3://noaa-rrfs-pds` (prototype data available) |
| **Resolution** | 3 km CONUS |
| **Domain** | CONUS + regional nests |
| **Access Strategy** | Kerchunk or Herbie (when mature) |

**Note:** Still in prototype phase. Monitor for operational transition in 2026. Will replace both HRRR and NAM.

---

## AI Weather Models

Emerging ML/AI models to benchmark against traditional NWP.

### NOAA EAGLE / GraphCast-GFS `Planned`

| Field | Details |
|-------|---------|
| **Purpose** | NOAA's operational AI model — GraphCast fine-tuned on GDAS analyses. Operational since Dec 2025. |
| **Format** | GRIB2 |
| **Cloud Source** | `s3://noaa-nws-graphcastgfs-pds` |
| **Archive Range** | Feb 2024 to present |
| **Resolution** | 0.25 deg global, 13 pressure levels |
| **Temporal** | 2 cycles/day (00Z, 12Z), 6-hourly to 16 days |
| **Domain** | Global |
| **Access Strategy** | Kerchunk — same GRIB2 pipeline as GFS |
| **Volume** | ~1-2 TB/year |

**Note:** Most accessible AI model output — already on AWS S3 in GRIB2, fits existing infrastructure.

### ECMWF AIFS — AI Forecasting System `Planned`

| Field | Details |
|-------|---------|
| **Purpose** | ECMWF's operational AI model. Among the best-performing AI weather models. |
| **Format** | GRIB2 |
| **Cloud Source** | Same as ECMWF IFS open data (rolling ~3 days) |
| **Archive Range** | Rolling only — must capture daily |
| **Resolution** | 0.25 deg global |
| **Temporal** | 4 cycles/day, 6-hourly to 15 days |
| **Domain** | Global |
| **Access Strategy** | Daily capture via Herbie (same pipeline as IFS) |
| **Herbie** | `Herbie(model='ecmwf', product='aifs')` |
| **Volume** | ~20-50 GB/day |

### AIWP Reforecast Archive `Planned`

| Field | Details |
|-------|---------|
| **Purpose** | Pre-computed multi-year reforecasts from major AI models. Built specifically for verification. |
| **Format** | GRIB2 / NetCDF |
| **Cloud Source** | `s3://noaa-oar-mlwp-data` |
| **Archive Range** | FourCastNetv2 & Pangu-Weather: Oct 2020+. GraphCast: Jan 2022+. Aurora: available. |
| **Resolution** | 0.25 deg global |
| **Domain** | Global |
| **Access Strategy** | Kerchunk or direct xarray/cfgrib |

**Note:** Single most valuable dataset for AI benchmarking. Pre-computed forecasts — no need to run inference. Enables apples-to-apples comparison across AI models from identical initial conditions.

### Self-Hosted AI Model Inference `Future`

For generating custom AI forecasts (not needed initially — use pre-computed archives above).

| Model | Developer | Framework | License |
|-------|-----------|-----------|---------|
| GraphCast | Google DeepMind | JAX | Non-commercial |
| GenCast | Google DeepMind | JAX | Non-commercial |
| Pangu-Weather | Huawei | ONNX | Non-commercial |
| FourCastNet v2 | NVIDIA | PyTorch | BSD-3 |
| Aurora | Microsoft | PyTorch | Non-commercial |

---

## Supplementary Resources

### WeatherBench2 (Google)

Standardized benchmark framework with pre-processed datasets in cloud-native Zarr at `gs://weatherbench2/datasets/`. Includes ERA5, IFS HRES forecasts, AI model output, climatology baselines, and METAR observations. Open-source evaluation framework at [github.com/google-research/weatherbench2](https://github.com/google-research/weatherbench2).

---

## Access Pattern Summary

| Pattern | Datasets | How it works |
|---------|----------|-------------|
| **Kerchunk references** | URMA, RTMA, GFS, GEFS, CFS, NBM, EAGLE, AIWP | Scan GRIB2 headers → JSON pointers → lazy byte-range reads from S3 |
| **Direct Zarr** | HRRR (`hrrrzarr`), ERA5 (ARCO), WeatherBench2 | Already cloud-native; `xr.open_zarr()` directly |
| **Daily capture** | ECMWF IFS, ECMWF AIFS | Rolling archive — pull via Herbie daily, store locally/GCS |
