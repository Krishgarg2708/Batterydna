"""Unit tests for the battery intelligence engines (independently testable)."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.battery_engine.confidence import data_confidence
from app.battery_engine.risk_assessment import assess_risks
from app.battery_engine.rul_prediction import estimate_rul
from app.battery_engine.second_life import assess_second_life
from app.battery_engine.soh_estimation import equivalent_full_cycles, estimate_soh
from app.battery_engine.valuation import estimate_value
from app.integrations.bms import SimulatedBMSAdapter

NOW = datetime.now(timezone.utc)


def mk_measurement(days_ago, **kw):
    base = dict(timestamp=NOW - timedelta(days=days_ago), pack_voltage=350.0,
                pack_current=10.0, soc_percent=60.0, temperature_c=25.0,
                max_cell_temp_c=27.0, min_cell_voltage=3.6, max_cell_voltage=3.62,
                internal_resistance_mohm=50.0, bms_reported_soh=None,
                cycle_count=None, fault_codes=[])
    base.update(kw)
    return SimpleNamespace(**base)


def mk_battery(chem="NMC", cap=64.0):
    return SimpleNamespace(chemistry=SimpleNamespace(value=chem),
                           nominal_capacity_kwh=cap, nominal_voltage=400.0,
                           manufacturing_date=NOW - timedelta(days=900),
                           is_demo=True)


def mk_session(days_ago, energy=30.0, fast=False, start_soc=20, end_soc=80):
    st = NOW - timedelta(days=days_ago)
    return SimpleNamespace(start_time=st, end_time=st + timedelta(hours=2),
                           start_soc=start_soc, end_soc=end_soc, energy_kwh=energy,
                           is_fast_charge=fast)


def test_no_data_means_no_fabricated_soh():
    r = estimate_soh(mk_battery(), [], [])
    assert r["insufficient_data"] is True
    assert r["soh_percent"] is None


def test_soh_tracks_bms_reports():
    ms = [mk_measurement(d, bms_reported_soh=92.0 - d * 0.001) for d in range(180, 0, -6)]
    ss = [mk_session(d) for d in range(180, 0, -6)]
    r = estimate_soh(mk_battery(), ms, ss)
    assert r["insufficient_data"] is False
    assert 85 <= r["soh_percent"] <= 96
    assert 0 < r["confidence"] <= 1


def test_equivalent_full_cycles():
    assert equivalent_full_cycles([mk_session(1, energy=64.0)] * 10, 64.0) == 10.0


def test_degradation_rate_detected():
    ms = [mk_measurement(d, bms_reported_soh=95.0 - (180 - d) / 30.44 * 1.5)
          for d in range(180, 0, -6)]
    r = estimate_soh(mk_battery(), ms, [mk_session(5)])
    assert r["degradation_rate_pct_per_month"] is not None
    assert 1.0 < r["degradation_rate_pct_per_month"] < 2.0


def test_thermal_risk_flagged():
    ms = [mk_measurement(3, max_cell_temp_c=57.0)]
    risks = assess_risks(mk_battery(), ms, {"soh_percent": 90})
    assert any(r["category"] == "thermal" and r["severity"] == "critical" for r in risks)
    assert all(r["is_screening_indicator"] for r in risks)


def test_cell_imbalance_flagged():
    ms = [mk_measurement(3, min_cell_voltage=3.3, max_cell_voltage=3.6)]
    risks = assess_risks(mk_battery(), ms, {"soh_percent": 90})
    assert any(r["category"] == "electrical" for r in risks)


def test_clean_battery_reports_normal_not_safe():
    risks = assess_risks(mk_battery(), [mk_measurement(3)], {"soh_percent": 92})
    assert risks[0]["severity"] == "normal"
    assert "not a safety guarantee" in risks[0]["description"]


def test_rul_refuses_without_trend():
    r = estimate_rul({"soh_percent": 95.0, "confidence": 0.2, "signals": {"age_months": 1}})
    assert r["insufficient_data"] is True


def test_rul_scenarios_order():
    soh = {"soh_percent": 90.0, "degradation_rate_pct_per_month": 0.4,
           "confidence": 0.8, "signals": {"age_months": 24}}
    normal = estimate_rul(soh, "normal")["estimated_months_remaining"]
    heavy = estimate_rul(soh, "heavy_usage")["estimated_months_remaining"]
    gentle = estimate_rul(soh, "reduced_charging_stress")["estimated_months_remaining"]
    assert heavy < normal < gentle


def test_second_life_never_on_soh_alone():
    risks = [{"category": "thermal", "severity": "critical", "title": "x"}]
    r = assess_second_life(mk_battery(), {"soh_percent": 85}, risks, {})
    assert r["suitability"] == "unsuitable"
    r2 = assess_second_life(mk_battery(), {"soh_percent": 75},
                            [{"category": "operational", "severity": "normal", "title": "ok"}],
                            {"fast_charging_share": 0.1})
    assert r2["requires_engineering_validation"] is True
    assert r2["required_inspection"]


def test_valuation_is_range_with_disclaimer():
    soh = {"soh_percent": 85.0, "confidence": 0.7}
    v = estimate_value(mk_battery(), soh, {"estimated_months_remaining": 40},
                       {"suitability": "suitable"}, warranty_active=True)
    assert v["value_low"] < v["value_high"]
    assert "not a guaranteed" in v["disclaimer"].lower()


def test_data_confidence_scales_with_coverage():
    few = data_confidence([mk_measurement(400)], NOW)
    many = data_confidence([mk_measurement(d) for d in range(120, 0, -1)], NOW)
    assert many["score"] > few["score"]


def test_bms_simulator_valid_output():
    adapter = SimulatedBMSAdapter(seed=1)
    assert adapter.authenticate({}) is True
    points = adapter.poll("dev-1", points=10)
    assert len(points) == 10
    assert all(not p.validate() for p in points)
