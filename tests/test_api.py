def reading(**kw):
    base = {
        "device_id": "bmc-01",
        "sensor": "temperature",
        "value": 25.0,
        "unit": "C",
        "recorded_at": "2026-01-01T10:00:00Z",
    }
    base.update(kw)
    return base


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_create_and_list(client):
    r = client.post("/readings", json=reading())
    assert r.status_code == 201
    assert r.json()["value"] == 25.0
    assert len(client.get("/readings").json()) == 1


def test_validation_rejects_bad_payload(client):
    r = client.post("/readings", json={"device_id": "", "sensor": "t", "value": "abc", "unit": "C"})
    assert r.status_code == 422


def test_batch_insert(client):
    payload = {"readings": [reading(value=v, recorded_at=f"2026-01-01T10:0{v}:00Z") for v in range(5)]}
    r = client.post("/readings/batch", json=payload)
    assert r.status_code == 201
    assert r.json() == {"inserted": 5}
    assert len(client.get("/readings").json()) == 5


def test_filters_and_time_range(client):
    client.post("/readings", json=reading(recorded_at="2026-01-01T10:00:00Z", value=1))
    client.post("/readings", json=reading(recorded_at="2026-01-01T11:00:00Z", value=2))
    client.post("/readings", json=reading(sensor="voltage", unit="V", value=3.3))
    client.post("/readings", json=reading(device_id="bmc-02", value=9))

    r = client.get("/readings", params={"device_id": "bmc-01", "sensor": "temperature"})
    assert len(r.json()) == 2

    r = client.get(
        "/readings",
        params={"device_id": "bmc-01", "sensor": "temperature", "start": "2026-01-01T10:30:00Z"},
    )
    assert [x["value"] for x in r.json()] == [2]


def test_pagination_and_ordering(client):
    for i in range(5):
        client.post("/readings", json=reading(value=i, recorded_at=f"2026-01-01T10:0{i}:00Z"))
    page = client.get("/readings", params={"limit": 2, "offset": 1}).json()
    assert [x["value"] for x in page] == [3, 2]  # newest first


def test_latest(client):
    client.post("/readings", json=reading(value=1, recorded_at="2026-01-01T10:00:00Z"))
    client.post("/readings", json=reading(value=7, recorded_at="2026-01-01T12:00:00Z"))
    r = client.get("/readings/latest", params={"device_id": "bmc-01", "sensor": "temperature"})
    assert r.json()["value"] == 7


def test_latest_404(client):
    r = client.get("/readings/latest", params={"device_id": "x", "sensor": "y"})
    assert r.status_code == 404


def test_stats(client):
    for v in (10, 20, 30):
        client.post("/readings", json=reading(value=v, recorded_at=f"2026-01-01T10:{v}:00Z"))
    s = client.get("/readings/stats", params={"device_id": "bmc-01", "sensor": "temperature"}).json()
    assert s["count"] == 3 and s["min"] == 10 and s["max"] == 30 and s["avg"] == 20


def test_devices(client):
    client.post("/readings", json=reading(device_id="b"))
    client.post("/readings", json=reading(device_id="a"))
    assert client.get("/devices").json() == ["a", "b"]
