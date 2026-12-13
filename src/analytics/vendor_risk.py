import sys
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "database"))
from db import get_engine

# Configurable thresholds (explain these in the README)
HIGH_ON_TIME_BELOW = 60.0
HIGH_DELAY_ABOVE = 4.0
MEDIUM_ON_TIME_BELOW = 75.0
MEDIUM_DELAY_ABOVE = 2.0
LOW_CONFIDENCE_BELOW = 10
MEDIUM_CONFIDENCE_BELOW = 15


def risk_band(on_time_rate, average_delay):
    if on_time_rate < HIGH_ON_TIME_BELOW or average_delay > HIGH_DELAY_ABOVE:
        return "High"
    if on_time_rate < MEDIUM_ON_TIME_BELOW or average_delay > MEDIUM_DELAY_ABOVE:
        return "Medium"
    return "Low"


def confidence(order_count):
    if order_count < LOW_CONFIDENCE_BELOW:
        return "low"
    if order_count < MEDIUM_CONFIDENCE_BELOW:
        return "medium"
    return "high"


if __name__ == "__main__":
    with get_engine().connect() as conn:
        rows = conn.execute(text(
            "SELECT v.vendor_name, vp.order_count, vp.on_time_rate, vp.average_delay "
            "FROM vendor_performance vp JOIN vendors v ON v.vendor_id = vp.vendor_id "
            "ORDER BY vp.on_time_rate ASC"
        )).fetchall()

    print(f"{'Vendor':<16}{'Orders':>7}{'On-time %':>11}{'Avg delay':>11}  {'Risk':<8}Confidence")
    counts = {"High": 0, "Medium": 0, "Low": 0}
    for name, n, rate, delay in rows:
        band = risk_band(float(rate), float(delay))
        counts[band] += 1
        print(f"{name:<16}{n:>7}{float(rate):>11.1f}{float(delay):>11.2f}  {band:<8}{confidence(n)}")
    print("\nSummary:", counts)