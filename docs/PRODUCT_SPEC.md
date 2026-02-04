# SynMax Weather - Product Specification

## Overview

SynMax Weather is a weather forecasting intelligence platform for energy and commodity markets. It helps users understand historical weather patterns, evaluate forecast model accuracy, and make informed decisions about which forecasts to trust for critical infrastructure and trading regions.

## Vision

**Phase 1:** Query historical weather and compare forecast model accuracy across regions
**Phase 2:** Benchmark custom models against the same ground truth
**Phase 3:** Train and run improved forecasting models

---

## User Personas

### Energy Trader
- **Goal:** Know which weather forecast to trust for trading decisions
- **Needs:** Quick access to current forecasts, historical accuracy by region, confidence scores
- **Regions:** Trading hubs (Henry Hub, Waha), production basins

### Operations / Risk Manager
- **Goal:** Assess weather risk to infrastructure (pipelines, facilities)
- **Needs:** Corridor-based queries, extreme event tracking, multi-day outlooks
- **Regions:** Pipeline networks, terminal facilities, storage sites

### Data Scientist / Analyst
- **Goal:** Evaluate forecast model performance, build internal models
- **Needs:** Bulk data access, accuracy metrics, API access, export capabilities
- **Regions:** All — often comparing across regions

### Researcher
- **Goal:** Benchmark new ML weather models against baselines
- **Needs:** Standardized evaluation framework, historical forecast archives
- **Regions:** Varies by research focus

---

## Phase 1: Query & Accuracy Intelligence

### Core Features

#### 1. Historical Weather Data
Query actual observed weather (URMA) for any supported region or geometry.

**Capabilities:**
- Regional statistics (mean, median, min, max, variance)
- Time series at configurable frequency (hourly, daily)
- Multi-variable queries (temperature, wind, precipitation, humidity, pressure)
- Date range selection with presets

**Example queries:**
- "Average temperature in the Permian Basin for the last 30 days"
- "Hourly wind speeds along Gulf Coast Express pipeline last week"

#### 2. Forecast Model Comparison
Compare predictions from multiple forecast models against observed actuals.

**Supported Models (Initial):**
| Model | Source | Resolution | Update Frequency |
|-------|--------|------------|------------------|
| HRRR | NOAA | 3km | Hourly |
| GFS | NOAA | 0.25° | 6-hourly |
| NAM | NOAA | 12km | 6-hourly |
| ECMWF | Open data | 0.4° | 12-hourly |

**Future expansion:** Commercial APIs (Tomorrow.io, DTN, etc.) — architecture should support pluggable forecast sources.

#### 3. Accuracy Metrics
Track forecast performance with standard meteorological metrics.

**Metrics:**
| Metric | Description | Use Case |
|--------|-------------|----------|
| MAE | Mean Absolute Error | Overall accuracy |
| RMSE | Root Mean Square Error | Penalizes large errors |
| Bias | Mean signed error | Systematic over/under prediction |
| Skill Score | Relative to baseline (climatology/persistence) | Model value-add |

**Dimensions:**
- By **lead time**: 1-day, 2-day, 3-day, 5-day, 7-day
- By **variable**: Temperature, wind speed, precipitation, etc.
- By **region**: Performance varies geographically
- By **season**: Models may perform differently in summer vs winter
- By **time period**: Rolling 30-day, 90-day, YTD, all-time

#### 4. Forecast Confidence / Trust Score
Recommend which model to trust for a given region and forecast horizon.

**Approach (TBD — needs refinement):**
- Weight recent accuracy more heavily (exponential decay)
- Consider lead-time-specific performance
- Account for current weather regime (e.g., stable vs active pattern)
- Output: Ranked models with confidence indicators

**Open question:** Exact algorithm for combining metrics into actionable recommendation.

#### 5. Current Conditions + Forecast View
Dashboard showing:
- Latest observations for a region
- Current forecasts from each model
- How models compare to each other
- Historical accuracy context ("HRRR has been most accurate here recently")

---

### Region Taxonomy

#### Production Basins (Polygon)
| Region | State(s) | Notes |
|--------|----------|-------|
| Permian Basin | TX, NM | Largest US oil basin |
| Eagle Ford | TX | Major shale play |
| Bakken | ND, MT | Oil-rich formation |
| Marcellus | PA, WV, OH | Largest US gas basin |
| Haynesville | LA, TX | Major gas play |
| DJ Basin (Niobrara) | CO, WY | Oil and gas |
| Anadarko | OK, TX | Mature basin |
| Appalachian | PA, WV, OH | Broader gas region |
| Utica | OH, PA, WV | Gas play |
| SCOOP/STACK | OK | Stacked plays |

#### Trading Hubs (Point/Small Polygon)
| Hub | Location | Market |
|-----|----------|--------|
| Henry Hub | LA | Benchmark US gas |
| Waha Hub | TX | Permian gas |
| Katy Hub | TX | Gulf Coast gas |
| Dominion South | PA | Appalachian gas |
| SoCal Citygate | CA | West Coast gas |
| Chicago Citygate | IL | Midwest gas |
| AECO | Alberta | Canadian gas |

#### Ports & LNG Terminals (Polygon)
| Facility | Location | Type |
|----------|----------|------|
| Sabine Pass | LA/TX | LNG Export |
| Freeport LNG | TX | LNG Export |
| Corpus Christi LNG | TX | LNG Export |
| Cameron LNG | LA | LNG Export |
| Cove Point | MD | LNG Export |
| Houston Ship Channel | TX | Port complex |

#### Pipeline Corridors (Polyline + Buffer)
*Geometry source: Internal SynMax pipeline dataset*

| Pipeline | Route | Capacity |
|----------|-------|----------|
| Gulf Coast Express | Permian → Agua Dulce | 2.0 Bcf/d |
| Permian Highway | Permian → Katy | 2.1 Bcf/d |
| Whistler | Permian → Agua Dulce | 2.0 Bcf/d |
| Mountain Valley | Appalachia → Southeast | 2.0 Bcf/d |
| Rover | Appalachia → Midwest | 3.25 Bcf/d |
| NEXUS | Appalachia → Midwest | 1.5 Bcf/d |

#### Custom Regions
Users can define custom areas of interest:
- Draw polygon on map
- Upload GeoJSON/Shapefile
- Define point + radius

---

### Geospatial Query Types

#### 1. Polygon Query (Current)
Weather statistics within a polygon boundary.

```
Input: Polygon geometry, date range, variables
Output: Time series of {mean, median, min, max, variance, coverage%}
```

#### 2. Point Query
Weather at a specific location.

```
Input: Lat/lon, date range, variables
Output: Time series of values (nearest grid point or interpolated)
```

#### 3. Corridor Query (New)
Weather along a linear feature (pipeline, transmission line, route).

```
Input: Polyline geometry, buffer distance, date range, variables
Output: Aggregated stats along corridor
```

**Aggregation options:**
- **Mean along corridor:** Average conditions
- **Min/Max along corridor:** Extreme values (useful for freeze risk)
- **Segment breakdown:** Stats for each N-mile segment
- **Worst-point tracking:** Where along the line is most extreme?

#### 4. Multi-Geometry Query
Query multiple geometries in a single request.

```
Input: Array of geometries (mixed types OK), date range, variables
Output: Results keyed by geometry ID
```

**Use case:** Portfolio view — "Show me weather for all my facilities"

---

### Data Architecture

#### Observation Data (Ground Truth)
| Source | Coverage | Resolution | Latency | Via |
|--------|----------|------------|---------|-----|
| URMA | CONUS | 2.5km | ~2hr | Herbie |
| RTMA | CONUS | 2.5km | ~1hr | Herbie |
| METAR | Point obs | Stations | Real-time | Future |

#### Forecast Data
| Source | Type | Horizons | Via |
|--------|------|----------|-----|
| HRRR | NWP | 0-18hr (48hr ext) | Herbie |
| GFS | NWP | 0-384hr | Herbie |
| NAM | NWP | 0-84hr | Herbie |
| ECMWF | NWP | 0-240hr | ecmwf-opendata |
| *Commercial* | *Various* | *Varies* | *Future: API* |

#### Pipeline Geometries
- Source: Internal SynMax dataset
- Format: GeoJSON / PostGIS
- Attributes: Name, operator, capacity, commodity, status

---

### Dashboard Pages (Phase 1)

#### Home Dashboard (`/`)
- Quick stats: Active regions, recent queries
- Search/select region
- Current conditions for favorited regions
- Model accuracy summary (which is winning lately?)

#### Region Explorer (`/regions`)
- Browse all regions by category
- Map view with selectable regions
- Search and filter
- Quick stats per region

#### Region Detail (`/regions/[id]`)
- Current conditions
- Recent weather chart
- Forecast comparison (all models)
- Historical accuracy for this region
- Export data

#### Query Builder (`/query`)
- Multi-region selection
- Date range picker
- Variable selection
- Geometry type selection (polygon/corridor/point)
- Execute and visualize results
- Save query for reuse

#### Model Comparison (`/compare` or `/accuracy`)
- Select region(s)
- Select models to compare
- Select time period and lead times
- Accuracy metrics table
- Performance charts over time
- Trust score / recommendation

#### Pipeline Corridor View (`/corridors`)
- Map showing pipeline routes
- Select pipeline → see weather along route
- Segment-by-segment breakdown
- Freeze risk / extreme weather alerts

---

## Phase 2: Model Benchmarking (Future)

**Goal:** Allow users to evaluate their own forecast models against the same ground truth.

**Features:**
- Upload forecast data (CSV, NetCDF, API push)
- Automatic evaluation against observations
- Comparison to public model baselines
- Standardized scorecards
- Leaderboard (optional)

---

## Phase 3: Model Training & Execution (Future)

**Goal:** Help users build and run better forecasting models.

**Features:**
- Training data preparation pipelines
- Integration with ML frameworks (PyTorch, etc.)
- GPU execution environment (Earth-2-Sim integration)
- Hyperparameter tuning
- Model versioning and A/B testing

---

## Open Questions

1. **Trust Score Algorithm**
   - How do we weight different metrics?
   - How much to weight recent vs historical accuracy?
   - How to handle models with different update frequencies?

2. **Corridor Sampling Strategy**
   - Sample points every N miles? Full raster mask?
   - How to handle very long pipelines efficiently?

3. **Forecast Archive**
   - How far back do we store forecast snapshots?
   - Storage cost vs query capability tradeoff

4. **User Authentication** ✅ Decided
   - Google OAuth via NextAuth.js (Auth.js)
   - Domain restriction: Only @synmax.com (or configured domains) can access
   - User-specific: favorites, saved queries, custom regions, API keys (Phase 2)

5. **Real-time Updates**
   - WebSocket for live forecast updates?
   - Push notifications for threshold alerts?

---

## Technical Notes

### API Design Principles
- RESTful endpoints for CRUD operations
- POST for complex queries (geometry in body)
- Consistent response schema across endpoints
- Pagination for large result sets
- Pluggable forecast source interface

### Performance Considerations
- Vectorized raster operations (no full dataset downloads)
- Redis caching for repeated queries
- Pre-computed regional statistics where possible
- Async processing for large corridor queries

### Extensibility
- Forecast sources as plugins (easy to add commercial APIs)
- Region types as configuration (YAML-driven)
- Metrics as composable functions
- Export formats as adapters

---

## Appendix: Weather Variables

| Variable | Units | Description |
|----------|-------|-------------|
| temperature_2m | °F / °C | Air temp at 2 meters |
| wind_speed_10m | mph / m/s | Wind at 10 meters |
| wind_direction_10m | degrees | Wind direction |
| wind_gust | mph / m/s | Maximum gust |
| precipitation | in / mm | Total precipitation |
| humidity_2m | % | Relative humidity |
| pressure_msl | mb / hPa | Sea-level pressure |
| cloud_cover | % | Total cloud coverage |
| visibility | mi / km | Horizontal visibility |
| dewpoint_2m | °F / °C | Dewpoint temperature |
