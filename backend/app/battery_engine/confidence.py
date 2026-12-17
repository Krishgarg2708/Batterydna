"""Data Confidence Engine.

A battery with incomplete records must not receive the same confidence
as a continuously monitored battery. Confidence is a 0..1 score built
from measurement completeness, freshness, and historical coverage.
"""
from datetime import datetime, timezone


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def data_confidence(measurements: list, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    n = len(measurements)
    if n == 0:
        return {"score": 0.0, "components": {}, "label": "no_data"}

    fields = ["pack_voltage", "soc_percent", "temperature_c",
              "internal_resistance_mohm", "bms_reported_soh"]
    present = sum(
        sum(1 for f in fields if getattr(m, f, None) is not None)
        for m in measurements
    )
    completeness = present / (n * len(fields))

    ts = sorted(_as_utc(m.timestamp) for m in measurements)
    span_days = max((ts[-1] - ts[0]).days, 0)
    coverage = min(span_days / 180.0, 1.0)          # 6 months of history = full marks
    volume = min(n / 100.0, 1.0)                     # 100+ points = full marks

    age_days = max((now - ts[-1]).days, 0)
    freshness = max(0.0, 1.0 - age_days / 90.0)      # stale after ~3 months

    score = round(0.3 * completeness + 0.25 * coverage + 0.2 * volume + 0.25 * freshness, 3)
    label = ("high" if score >= 0.75 else
             "moderate" if score >= 0.45 else
             "low")
    return {
        "score": score,
        "label": label,
        "components": {
            "measurement_completeness": round(completeness, 3),
            "historical_coverage": round(coverage, 3),
            "data_volume": round(volume, 3),
            "data_freshness": round(freshness, 3),
        },
    }
