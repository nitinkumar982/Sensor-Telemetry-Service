-- Reference PostgreSQL schema (the app creates the same tables via SQLAlchemy on startup).
CREATE TABLE IF NOT EXISTS readings (
    id          SERIAL PRIMARY KEY,
    device_id   VARCHAR(64)      NOT NULL,
    sensor      VARCHAR(64)      NOT NULL,
    value       DOUBLE PRECISION NOT NULL,
    unit        VARCHAR(16)      NOT NULL,
    recorded_at TIMESTAMPTZ      NOT NULL,
    created_at  TIMESTAMPTZ      NOT NULL DEFAULT now()
);

-- Main access pattern: one device + one sensor over a time range, newest first.
CREATE INDEX IF NOT EXISTS ix_readings_device_sensor_time
    ON readings (device_id, sensor, recorded_at);

-- Time-range scans across all devices.
CREATE INDEX IF NOT EXISTS ix_readings_recorded_at
    ON readings (recorded_at);
