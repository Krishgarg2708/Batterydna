"""State of Health estimation engine.

Methodology (model version soh-fusion-1.0):
1. If BMS-reported SOH values exist, use a recency-weighted robust average
   as the primary signal (labelled bms_reported-derived).
2. Capacity-throughput check: equivalent full cycles from charging sessions
   combined with chemistry-specific cycle-fade curves provide a secondary
   model estimate.
3. The two are fused, weighted by data confidence. Measured values are never
   fabricated — when no data is available, the engine reports that plainly.
"""
from datetime import datetime, timezone

import numpy as np

from app.battery_engine.confidence import data_confidence

MODEL_VERSION = "soh-fusion-1.0"

# Chemistry-specific fade per equivalent full cycle (fraction), first-order
# baselines drawn from published cycle-life ranges; configurable per deployment.
CHEMISTRY_FADE_PER_CYCLE = {
    "LFP": 0.000055,       # ~3000-4000 cycles to 80 %
    "NMC": 0.00013,        # ~1500-2000 cycles to 80 %
    "NCA": 0.00015,
    "LI_ION": 0.00013,
    "LEAD_ACID": 0.00045,
    "OTHER": 0.00015,
}
CALENDAR_FADE_PER_MONTH = {
    "LFP": 0.0008, "NMC": 0.0015, "NCA": 0.0016,
    "LI_ION": 0.0015, "LEAD_ACID": 0.0030, "OTHER": 0.0015,
}


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def equivalent_full_cycles(charging_sessions: list, nominal_capacity_kwh: float) -> float:
    if nominal_capacity_kwh <= 0:
        return 0.0
    total = sum(s.energy_kwh for s in charging_sessions)
    return round(total / nominal_capacity_kwh, 1)


def estimate_soh(battery, measurements: list, charging_sessions: list,
                 now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    conf = data_confidence(measurements, now)

    bms_soh_points = [(m.timestamp, m.bms_reported_soh)
                      for m in measurements if m.bms_reported_soh is not None]
    efc = equivalent_full_cycles(charging_sessions, battery.nominal_capacity_kwh)

    chem = battery.chemistry.value if hasattr(battery.chemistry, "value") else str(battery.chemistry)
    age_months = 0.0
    if battery.manufacturing_date:
        age_months = max((now - _as_utc(battery.manufacturing_date)).days / 30.44, 0)

    # --- throughput + calendar model estimate
    cycle_fade = CHEMISTRY_FADE_PER_CYCLE.get(chem, 0.00015) * efc
    calendar_fade = CALENDAR_FADE_PER_MONTH.get(chem, 0.0015) * age_months
    model_soh = max(0.0, 100.0 * (1.0 - cycle_fade - calendar_fade))

    # --- BMS-reported signal (recency-weighted median-of-recent)
    bms_soh = None
    if bms_soh_points:
        bms_soh_points.sort(key=lambda p: _as_utc(p[0]))
        recent = [v for _, v in bms_soh_points[-10:]]
        bms_soh = float(np.median(recent))

    if bms_soh is None and not charging_sessions and not measurements:
        return {
            "soh_percent": None,
            "insufficient_data": True,
            "confidence": 0.0,
            "methodology": "No measurements available — SOH cannot be estimated. "
                           "BatteryDNA does not fabricate health metrics.",
            "model_version": MODEL_VERSION,
        }

    if bms_soh is not None:
        w = min(0.75, 0.4 + conf["score"] * 0.5)   # trust BMS more when data is good
        soh = w * bms_soh + (1 - w) * model_soh
        method = ("Fusion of BMS-reported SOH (recency-weighted median) and "
                  "chemistry-specific throughput/calendar fade model.")
    else:
        soh = model_soh
        method = ("Model estimate only (chemistry-specific throughput + calendar "
                  "fade); no BMS-reported SOH available.")

    soh = round(min(soh, 100.0), 1)
    est_capacity = round(battery.nominal_capacity_kwh * soh / 100.0, 2)

    # degradation rate: linear fit of BMS SOH over time if >= 5 points
    rate = None
    if len(bms_soh_points) >= 5:
        t0 = _as_utc(bms_soh_points[0][0])
        xs = np.array([(_as_utc(t) - t0).days / 30.44 for t, _ in bms_soh_points])
        ys = np.array([v for _, v in bms_soh_points])
        if np.ptp(xs) > 0:
            slope = float(np.polyfit(xs, ys, 1)[0])
            rate = round(-slope, 3)  # % lost per month (positive = fading)

    return {
        "soh_percent": soh,
        "estimated_capacity_kwh": est_capacity,
        "capacity_fade_percent": round(100.0 - soh, 1),
        "equivalent_full_cycles": efc,
        "degradation_rate_pct_per_month": rate,
        "confidence": conf["score"],
        "confidence_components": conf["components"],
        "methodology": method,
        "model_version": MODEL_VERSION,
        "insufficient_data": False,
        "signals": {
            "bms_reported_soh": bms_soh,
            "model_estimated_soh": round(model_soh, 1),
            "age_months": round(age_months, 1),
        },
    }
