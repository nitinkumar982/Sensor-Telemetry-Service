# Sensor Telemetry Service

![CI](https://github.com/<your-username>/sensor-telemetry-service/actions/workflows/ci.yml/badge.svg)

REST API to **ingest, store and query time-series sensor readings**, built as the backend for my
[Mini BMC firmware project](https://github.com/<your-username>/mini-bmc) (BME280 temperature/humidity/pressure, INA219 voltage/current).

**Stack:** Python 3.12 · FastAPI · SQLAlchemy 2.0 · PostgreSQL 16 · Docker · GitHub Actions

## Features
- Single and batch ingestion (up to 1000 readings per request)
- Query by device, sensor and time range, with pagination (newest first)
- Latest reading and min/max/avg/count statistics per device + sensor
- PostgreSQL schema (`db/schema.sql`) with a composite index on `(device_id, sensor, recorded_at)` for the main query pattern, plus a time index
- Input validation with Pydantic; auto-generated OpenAPI docs at `/docs`
- Unit tests (SQLite) and integration tests against real PostgreSQL, including an `EXPLAIN` check that range queries use the composite index
- Dockerized deployment (API + Postgres via Compose) with a GitHub Actions pipeline: unit → integration → Docker build and smoke test

## Run with Docker
```bash
docker compose up --build
# API:  http://localhost:8000
# Docs: http://localhost:8000/docs
```

## Run locally
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
export DATABASE_URL=postgresql+psycopg2://telemetry:telemetry@localhost:5432/telemetry
uvicorn app.main:app --reload
```

## Try it with simulated Mini BMC data
```bash
python scripts/send_sample_data.py --count 60      # backfills BME280 + INA219 style readings
curl 'localhost:8000/readings/latest?device_id=mini-bmc-01&sensor=temperature'
```
On the real Mini BMC, the daemon POSTs its sensor readings to `/readings/batch` in the same format.

## Tests
```bash
pytest -q    # unit tests (in-memory SQLite); integration tests are skipped

# Integration tests against a real PostgreSQL:
docker run -d --name pgtest -e POSTGRES_USER=telemetry -e POSTGRES_PASSWORD=telemetry \
  -e POSTGRES_DB=telemetry_test -p 5432:5432 postgres:16-alpine
TEST_DATABASE_URL=postgresql+psycopg2://telemetry:telemetry@localhost:5432/telemetry_test pytest -q
```

## API
| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness + DB check |
| POST | `/readings` | Ingest one reading |
| POST | `/readings/batch` | Ingest many readings |
| GET | `/readings` | List; filters `device_id`, `sensor`, `start`, `end`, `limit`, `offset` |
| GET | `/readings/latest` | Latest reading for `device_id` + `sensor` |
| GET | `/readings/stats` | count/min/max/avg for `device_id` + `sensor` (optional time range) |
| GET | `/devices` | Distinct device IDs |

### Example
```bash
curl -X POST localhost:8000/readings -H 'Content-Type: application/json' -d '{
  "device_id": "mini-bmc-01", "sensor": "temperature", "value": 27.4, "unit": "C"
}'

curl 'localhost:8000/readings/stats?device_id=mini-bmc-01&sensor=temperature'
```

## Project layout
```
app/        FastAPI app, models, schemas, DB session
db/         Reference PostgreSQL schema
scripts/    Mini BMC data simulator
tests/      Unit + PostgreSQL integration tests
Dockerfile, docker-compose.yml, .github/workflows/ci.yml
```

## Next steps
- Alembic migrations
- Time-based partitioning / TimescaleDB for large volumes
- API-key auth (the Device Monitoring Dashboard adds token auth on top)
