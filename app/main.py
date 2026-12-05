from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .db import Base, engine, get_db
from .models import Reading
from .schemas import BatchCreate, ReadingCreate, ReadingOut, Stats


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Sensor Telemetry Service",
    description="Ingest, store and query time-series sensor readings (e.g. from the Mini BMC).",
    version="1.0.0",
    lifespan=lifespan,
)


def _to_row(r: ReadingCreate) -> Reading:
    return Reading(
        device_id=r.device_id,
        sensor=r.sensor,
        value=r.value,
        unit=r.unit,
        recorded_at=r.recorded_at or datetime.now(timezone.utc),
    )


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(select(1))
    return {"status": "ok"}


@app.post("/readings", response_model=ReadingOut, status_code=status.HTTP_201_CREATED)
def create_reading(payload: ReadingCreate, db: Session = Depends(get_db)):
    row = _to_row(payload)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@app.post("/readings/batch", status_code=status.HTTP_201_CREATED)
def create_batch(payload: BatchCreate, db: Session = Depends(get_db)):
    db.add_all([_to_row(r) for r in payload.readings])
    db.commit()
    return {"inserted": len(payload.readings)}


@app.get("/readings", response_model=list[ReadingOut])
def list_readings(
    device_id: str | None = None,
    sensor: str | None = None,
    start: datetime | None = Query(None, description="Inclusive lower bound (ISO 8601)"),
    end: datetime | None = Query(None, description="Exclusive upper bound (ISO 8601)"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    q = select(Reading)
    if device_id:
        q = q.where(Reading.device_id == device_id)
    if sensor:
        q = q.where(Reading.sensor == sensor)
    if start:
        q = q.where(Reading.recorded_at >= start)
    if end:
        q = q.where(Reading.recorded_at < end)
    q = q.order_by(Reading.recorded_at.desc(), Reading.id.desc()).limit(limit).offset(offset)
    return db.scalars(q).all()


@app.get("/readings/latest", response_model=ReadingOut)
def latest_reading(device_id: str, sensor: str, db: Session = Depends(get_db)):
    q = (
        select(Reading)
        .where(Reading.device_id == device_id, Reading.sensor == sensor)
        .order_by(Reading.recorded_at.desc(), Reading.id.desc())
        .limit(1)
    )
    row = db.scalars(q).first()
    if row is None:
        raise HTTPException(status_code=404, detail="No readings for that device/sensor")
    return row


@app.get("/readings/stats", response_model=Stats)
def reading_stats(
    device_id: str,
    sensor: str,
    start: datetime | None = None,
    end: datetime | None = None,
    db: Session = Depends(get_db),
):
    q = select(
        func.count(Reading.id),
        func.min(Reading.value),
        func.max(Reading.value),
        func.avg(Reading.value),
    ).where(Reading.device_id == device_id, Reading.sensor == sensor)
    if start:
        q = q.where(Reading.recorded_at >= start)
    if end:
        q = q.where(Reading.recorded_at < end)
    count, mn, mx, avg = db.execute(q).one()
    return Stats(device_id=device_id, sensor=sensor, count=count, min=mn, max=mx, avg=avg)


@app.get("/devices", response_model=list[str])
def list_devices(db: Session = Depends(get_db)):
    return list(db.scalars(select(Reading.device_id).distinct().order_by(Reading.device_id)))
