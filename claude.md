# SynMax Weather

Weather forecasting benchmark platform - a monolith backend with Next.js dashboard.

For local development, use the synmax-weather environment. If it is not set up, set it up first using the requirements.txt file.

For new features, first checkout a new branch on git and do development there

Be efficient about geospatial data queries, code generation and handling. For example, while querying data for polygons in a raster, use vectorized operations, and don't fetch the entire dataset from remote to local first. Try to minimize large data transfers.

## Architecture

```
synmax-weather/
├── backend/              # Single FastAPI service
│   ├── app/
│   │   ├── api/v1/       # All endpoints
│   │   ├── core/         # Config, DB, cache
│   │   ├── services/     # Business logic
│   │   ├── models/       # SQLAlchemy ORM
│   │   └── schemas/      # Pydantic
│   ├── tests/
│   └── notebooks/
├── dashboard/            # Next.js frontend
└── docker-compose.yml
```

## Running Locally

```bash
# Infrastructure
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up -d

# Backend (port 8000)
cd backend
conda activate synmax-weather
uvicorn app.main:app --reload

# Dashboard (port 3000)
cd dashboard
npm run dev
```

## Key Files

### Backend Core
- `app/main.py` - FastAPI app, lifespan, CORS
- `app/core/config.py` - Settings via pydantic-settings
- `app/core/database.py` - Async SQLAlchemy
- `app/core/cache.py` - Redis wrapper

### API Endpoints
- `app/api/v1/data.py` - Weather data, URMA queries
- `app/api/v1/regions.py` - Geographic regions
- `app/api/v1/metrics.py` - Accuracy metrics (stubs)
- `app/api/v1/models.py` - Model execution (stubs)

### Business Logic
- `app/services/urma_query_engine.py` - URMA data via Herbie
- `app/services/regions.py` - Region management
- `app/services/urma_spatial_analysis.py` - Spatial masking

## Data Flow

1. **URMA Query**: POST `/api/v1/data/urma/regional-stats`
   - Uses Herbie to fetch NOAA URMA data
   - Masks to region geometry via regionmask
   - Returns regional statistics (mean, median, variance)

2. **Regions**: GET `/api/v1/regions`
   - Loads from `data_config.yaml`
   - Supports metros, trading hubs, ports

## Common Tasks

### Add new endpoint
1. Create route in `app/api/v1/`
2. Register in `app/api/v1/router.py`
3. Add schemas if needed

### Add new region type
1. Update `data_config.yaml`
2. Add shapefile to GCS or local

### Run specific notebook
```bash
cd backend
jupyter lab notebooks/
```

## Environment

Uses conda env `synmax-weather` with:
- Python 3.9
- FastAPI, SQLAlchemy, Redis
- Herbie (NOAA data)
- GeoPandas, xarray, regionmask

## Database

PostgreSQL with tables:
- `weather_data` - Cached weather observations
- `geographic_region` - Region definitions
- `data_source` - Data source metadata

## External Dependencies

- **NOAA**: URMA, HRRR data via Herbie
- **GCS**: Region shapefiles (smx-weather-data bucket)
- **PostgreSQL**: Metadata storage
- **Redis**: Query caching

## What's Not Implemented

- `metrics.py` endpoints - Need forecast vs observation comparison logic
- `models.py` execution - Need Celery + GPU setup for Earth-2-Sim
- User authentication
- WebSocket real-time updates
