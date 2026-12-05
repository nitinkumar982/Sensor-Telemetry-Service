#!/usr/bin/env python3
"""Simulate the Mini BMC pushing BME280 + INA219 readings to the telemetry service.

Usage: python scripts/send_sample_data.py [--url http://localhost:8000] [--count 60] [--interval 0]
Uses only the standard library.
"""
import argparse
import json
import math
import random
import time
import urllib.request
from datetime import datetime, timedelta, timezone


def post(url: str, payload: dict) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req) as resp:
        return json.load(resp)


def sample(t: datetime, i: int, device: str) -> list[dict]:
    ts = t.isoformat()
    return [
        {"device_id": device, "sensor": "temperature", "unit": "C",
         "value": round(27 + 2 * math.sin(i / 10) + random.uniform(-0.2, 0.2), 2), "recorded_at": ts},
        {"device_id": device, "sensor": "humidity", "unit": "%",
         "value": round(45 + 5 * math.cos(i / 15) + random.uniform(-0.5, 0.5), 2), "recorded_at": ts},
        {"device_id": device, "sensor": "pressure", "unit": "hPa",
         "value": round(1008 + random.uniform(-0.8, 0.8), 2), "recorded_at": ts},
        {"device_id": device, "sensor": "bus_voltage", "unit": "V",
         "value": round(5.0 + random.uniform(-0.05, 0.05), 3), "recorded_at": ts},
        {"device_id": device, "sensor": "current", "unit": "mA",
         "value": round(220 + random.uniform(-15, 15), 1), "recorded_at": ts},
    ]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://localhost:8000")
    p.add_argument("--device", default="mini-bmc-01")
    p.add_argument("--count", type=int, default=60, help="number of time steps (5 readings each)")
    p.add_argument("--interval", type=float, default=0, help="seconds between posts (0 = backfill instantly)")
    a = p.parse_args()

    start = datetime.now(timezone.utc) - timedelta(seconds=a.count)
    for i in range(a.count):
        t = start + timedelta(seconds=i)
        post(f"{a.url}/readings/batch", {"readings": sample(t, i, a.device)})
        if a.interval:
            time.sleep(a.interval)
    print(f"Sent {a.count * 5} readings for {a.device}")


if __name__ == "__main__":
    main()
