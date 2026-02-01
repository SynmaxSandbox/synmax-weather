# SynMax Weather

Weather forecasting benchmark and analysis platform.

## Quick Start

```bash
# Start database and redis
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up -d

# Run backend
cd backend
conda activate synmax-weather
uvicorn app.main:app --reload

# Run dashboard (separate terminal)
cd dashboard
npm install && npm run dev
```

- Backend API: http://localhost:8000/docs
- Dashboard: http://localhost:3000

## Project Structure

```
synmax-weather/
├── backend/           # FastAPI backend (single service)
│   ├── app/
│   │   ├── api/v1/    # API endpoints
│   │   │   ├── data.py      # Weather data & URMA queries
│   │   │   ├── regions.py   # Geographic regions
│   │   │   ├── metrics.py   # Accuracy metrics
│   │   │   └── models.py    # ML model execution
│   │   ├── core/      # Config, database, cache
│   │   ├── services/  # Business logic (URMA, regions, etc.)
│   │   ├── models/    # SQLAlchemy models
│   │   └── schemas/   # Pydantic schemas
│   ├── tests/
│   └── notebooks/
├── dashboard/         # Next.js frontend
└── docker-compose.yml
```

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /api/v1/regions` | List geographic regions |
| `POST /api/v1/data/urma/regional-stats` | Query URMA weather data |
| `GET /api/v1/metrics/compare` | Compare model accuracy |
| `POST /api/v1/models/runs` | Execute model run |

## Configuration

Copy `backend/.env.example` to `backend/.env`:

```bash
DATABASE_URL=postgresql://weather:weather_dev@localhost:5432/weather
REDIS_URL=redis://localhost:6379/0
DEBUG=true
```

## Development

```bash
# Run tests
cd backend && pytest

# Format code
black app/ && isort app/
```
