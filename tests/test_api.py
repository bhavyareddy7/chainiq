import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "api"))
from main import app

client = TestClient(app)


def test_health_labels_data_as_synthetic():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["data"] == "synthetic demo data"


def test_vendor_18_is_high_risk_with_low_confidence():
    r = client.get("/vendors/18")
    assert r.status_code == 200
    v = r.json()
    assert v["risk_band"] == "High"
    assert v["history_confidence"] == "low"
    assert v["is_synthetic"] == 1


def test_unknown_vendor_returns_404():
    assert client.get("/vendors/999999").status_code == 404


def test_orders_filter_open_returns_only_open():
    r = client.get("/orders", params={"status": "open", "limit": 500})
    assert r.status_code == 200
    assert len(r.json()) > 0
    assert all(o["status"] == "open" for o in r.json())


def test_orders_rejects_bad_status():
    assert client.get("/orders", params={"status": "banana"}).status_code == 422


def test_delivery_kpis_have_expected_fields():
    k = client.get("/analytics/delivery").json()
    for key in ["delivered_orders", "on_time_rate", "open_orders", "overdue_orders"]:
        assert key in k


def test_tracking_event_rejects_unknown_event_name():
    r = client.post("/shipments/14/events",
                    json={"event_name": "Teleported", "event_timestamp": "2026-12-13T10:00:00"})
    assert r.status_code == 422


def test_tracking_event_rejects_future_timestamp():
    r = client.post("/shipments/14/events",
                    json={"event_name": "Processing", "event_timestamp": "2099-01-01T10:00:00"})
    assert r.status_code == 422


def test_tracking_event_unknown_shipment_returns_404():
    r = client.post("/shipments/999999/events",
                    json={"event_name": "Processing", "event_timestamp": "2026-12-13T10:00:00"})
    assert r.status_code == 404


def test_decision_support_for_unknown_order_returns_404():
    assert client.get("/orders/999999/decision-support").status_code == 404