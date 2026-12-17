"""Charging & usage intelligence."""
from datetime import timezone


def _utc(dt):
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def usage_analytics(battery, measurements: list, charging_sessions: list) -> dict:
    temps = [m.temperature_c for m in measurements if m.temperature_c is not None]
    socs = [m.soc_percent for m in measurements if m.soc_percent is not None]

    n = len(charging_sessions)
    fast = [s for s in charging_sessions if s.is_fast_charge]
    durations = [max((_utc(s.end_time) - _utc(s.start_time)).total_seconds() / 3600, 0)
                 for s in charging_sessions]
    deep = [s for s in charging_sessions if s.start_soc < 10]
    high_soc_ends = [s for s in charging_sessions if s.end_soc > 95]
    energy = sum(s.energy_kwh for s in charging_sessions)
    efc = round(energy / battery.nominal_capacity_kwh, 1) if battery.nominal_capacity_kwh else 0

    insights = []
    if n:
        fast_ratio = len(fast) / n
        if fast_ratio > 0.5:
            insights.append("High fast-charging share (>50%) — a pattern associated "
                            "with accelerated degradation for most Li-ion chemistries.")
        if len(deep) / n > 0.2:
            insights.append("Frequent deep discharges below 10% SOC detected.")
        if len(high_soc_ends) / n > 0.7:
            insights.append("Battery is routinely charged above 95% — sustained "
                            "high-SOC exposure accelerates calendar aging.")
    if temps and max(temps) > 45:
        insights.append(f"Operating temperature peaked at {max(temps):.1f} °C — "
                        "thermal stress events present in the record.")
    if not insights:
        insights.append("Charging behavior within normal operating patterns.")

    return {
        "total_charging_sessions": n,
        "equivalent_full_cycles": efc,
        "total_energy_throughput_kwh": round(energy, 1),
        "avg_charging_duration_h": round(sum(durations) / n, 2) if n else None,
        "fast_charging_sessions": len(fast),
        "fast_charging_share": round(len(fast) / n, 2) if n else None,
        "deep_discharge_events": len(deep),
        "avg_operating_temp_c": round(sum(temps) / len(temps), 1) if temps else None,
        "max_recorded_temp_c": round(max(temps), 1) if temps else None,
        "avg_soc_percent": round(sum(socs) / len(socs), 1) if socs else None,
        "insights": insights,
    }
