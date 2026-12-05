"""Integration tests against a real PostgreSQL instance.

Run with:  TEST_DATABASE_URL=postgresql+psycopg2://user:pass@host/db pytest tests/test_integration.py
Skipped automatically when TEST_DATABASE_URL is not set.
"""
import os
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.db import Base, get_db
from app.main import app

TEST_URL = os.getenv("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(not TEST_URL, reason="TEST_DATABASE_URL not set")


@pytest.fixture()
def pg():
    engine = create_engine(TEST_URL)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    yield engine, TestClient(app)
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_schema_has_expected_indexes(pg):
    engine, _ = pg
    idx = {i["name"]: i["column_names"] for i in inspect(engine).get_indexes("readings")}
    assert idx["ix_readings_device_sensor_time"] == ["device_id", "sensor", "recorded_at"]
    assert idx["ix_readings_recorded_at"] == ["recorded_at"]


def test_timestamps_are_timestamptz(pg):
    engine, _ = pg
    with engine.connect() as c:
        dtype = c.execute(
            text(
                "SELECT data_type FROM information_schema.columns "
                "WHERE table_name='readings' AND column_name='recorded_at'"
            )
        ).scalar_one()
    assert dtype == "timestamp with time zone"


def test_ingest_query_roundtrip(pg):
    _, client = pg
    base = datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc)
    readings = [
        {
            "device_id": "bmc-01",
            "sensor": "temperature",
            "value": 20 + i,
            "unit": "C",
            "recorded_at": (base + timedelta(minutes=i)).isoformat(),
        }
        for i in range(10)
    ]
    assert client.post("/readings/batch", json={"readings": readings}).json() == {"inserted": 10}

    rng = client.get(
        "/readings",
        params={
            "device_id": "bmc-01",
            "sensor": "temperature",
            "start": (base + timedelta(minutes=3)).isoformat(),
            "end": (base + timedelta(minutes=6)).isoformat(),
        },
    ).json()
    assert [r["value"] for r in rng] == [25, 24, 23]  # end exclusive, newest first

    stats = client.get(
        "/readings/stats", params={"device_id": "bmc-01", "sensor": "temperature"}
    ).json()
    assert stats["count"] == 10 and stats["min"] == 20 and stats["max"] == 29 and stats["avg"] == 24.5

    latest = client.get(
        "/readings/latest", params={"device_id": "bmc-01", "sensor": "temperature"}
    ).json()
    assert latest["value"] == 29


def test_range_query_uses_composite_index(pg):
    """With realistic cardinality (many devices), the planner should use the composite index."""
    engine, _ = pg
    with engine.begin() as c:
        c.execute(
            text(
                """
                INSERT INTO readings (device_id, sensor, value, unit, recorded_at, created_at)
                SELECT 'bmc-' || (g % 200), 'temperature', random() * 40, 'C',
                       timestamptz '2026-01-01' + (g || ' seconds')::interval, now()
                FROM generate_series(1, 40000) AS g
                """
            )
        )
        c.execute(text("ANALYZE readings"))
        plan = "\n".join(
            r[0]
            for r in c.execute(
                text(
                    "EXPLAIN SELECT * FROM readings "
                    "WHERE device_id='bmc-1' AND sensor='temperature' "
                    "AND recorded_at >= '2026-01-01T00:05:00Z' "
                    "ORDER BY recorded_at DESC LIMIT 50"
                )
            )
        )
    assert "ix_readings_device_sensor_time" in plan, plan
    assert "Seq Scan" not in plan, plan
