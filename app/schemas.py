from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ReadingCreate(BaseModel):
    device_id: str = Field(min_length=1, max_length=64, examples=["mini-bmc-01"])
    sensor: str = Field(min_length=1, max_length=64, examples=["temperature"])
    value: float = Field(examples=[27.4])
    unit: str = Field(min_length=1, max_length=16, examples=["C"])
    recorded_at: datetime | None = None

    @field_validator("recorded_at")
    @classmethod
    def ensure_tz(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            return v.replace(tzinfo=timezone.utc)
        return v


class ReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: str
    sensor: str
    value: float
    unit: str
    recorded_at: datetime


class BatchCreate(BaseModel):
    readings: list[ReadingCreate] = Field(min_length=1, max_length=1000)


class Stats(BaseModel):
    device_id: str
    sensor: str
    count: int
    min: float | None
    max: float | None
    avg: float | None
