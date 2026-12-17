"""BatteryDNA Intelligence Score (0-100), explainable, component-based.

NOT a certified battery safety rating — a composite operational indicator.
"""
SEVERITY_PENALTY = {"critical": 60, "high": 35, "moderate": 15, "low": 5, "normal": 0}


def intelligence_score(soh_result: dict, risks: list[dict], usage: dict) -> dict:
    soh = soh_result.get("soh_percent")
    conf = soh_result.get("confidence", 0.0)

    health = (soh or 0.0)                                    # 0-100
    worst_penalty = max((SEVERITY_PENALTY[r["severity"]] for r in risks), default=0)
    risk_component = max(0.0, 100.0 - worst_penalty)

    rate = soh_result.get("degradation_rate_pct_per_month")
    if rate is None:
        degradation_component = 60.0
    else:
        degradation_component = max(0.0, 100.0 - min(rate, 2.0) / 2.0 * 100.0)

    fast_share = usage.get("fast_charging_share") or 0.0
    deep = usage.get("deep_discharge_events") or 0
    behavior_component = max(0.0, 100.0 - fast_share * 40.0 - min(deep, 20) * 2.0)

    data_component = conf * 100.0

    weights = {"health": 0.35, "risk": 0.25, "degradation": 0.15,
               "behavior": 0.15, "data_completeness": 0.10}
    components = {
        "health": round(health, 1),
        "risk": round(risk_component, 1),
        "degradation": round(degradation_component, 1),
        "behavior": round(behavior_component, 1),
        "data_completeness": round(data_component, 1),
    }
    total = round(sum(components[k] * w for k, w in weights.items()), 1)
    return {
        "score": total,
        "components": components,
        "weights": weights,
        "explanation": "Weighted composite of health, open risk indicators, degradation "
                       "trend, charging behavior, and data completeness.",
        "note": "Not a certified battery safety rating.",
    }
