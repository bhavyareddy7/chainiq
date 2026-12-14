import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "analytics"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "database"))

from vendor_risk import confidence, risk_band


def test_high_when_on_time_rate_is_low():
    assert risk_band(44.44, 1.0) == "High"


def test_high_when_delay_is_long():
    assert risk_band(90.0, 4.67) == "High"


def test_medium_when_between_limits():
    assert risk_band(70.0, 1.0) == "Medium"
    assert risk_band(90.0, 3.0) == "Medium"


def test_low_when_both_within_limits():
    assert risk_band(90.0, 1.0) == "Low"


def test_boundaries_are_not_high():
    assert risk_band(60.0, 4.0) == "Medium"


def test_confidence_levels():
    assert confidence(9) == "low"
    assert confidence(10) == "medium"
    assert confidence(14) == "medium"
    assert confidence(15) == "high"