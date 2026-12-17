"""Second-Life Suitability Intelligence.

Configurable application thresholds. A battery is never approved on SOH
alone: thermal history, cell consistency, and risk findings all gate the
recommendation, and physical inspection + engineering validation are
always required before deployment.
"""
APPLICATION_THRESHOLDS = {
    # application: (min SOH %, max allowed severity among open risks)
    "continued_ev_use":     {"min_soh": 80, "blocked_by": {"critical", "high"}},
    "commercial_storage":   {"min_soh": 70, "blocked_by": {"critical", "high"}},
    "residential_storage":  {"min_soh": 65, "blocked_by": {"critical", "high"}},
    "solar_storage":        {"min_soh": 60, "blocked_by": {"critical", "high"}},
    "backup_power":         {"min_soh": 55, "blocked_by": {"critical"}},
    "industrial_storage":   {"min_soh": 60, "blocked_by": {"critical", "high"}},
}

SEVERITY_RANK = {"critical": 4, "high": 3, "moderate": 2, "low": 1, "normal": 0}


def assess_second_life(battery, soh_result: dict, risks: list[dict],
                       usage: dict) -> dict:
    soh = soh_result.get("soh_percent")
    base = {
        "requires_engineering_validation": True,
        "required_inspection": [
            "Qualified physical inspection (casing, connectors, swelling)",
            "Cell-level capacity and impedance verification",
            "Insulation resistance test",
            "Review of BMS event log by qualified engineer",
        ],
    }
    if soh is None:
        return {**base, "suitability": "needs_inspection",
                "recommended_application": None,
                "limitations": ["No health data — assessment requires laboratory testing."],
                "detail": {"reason": "insufficient_data"}}

    open_sev = {r["severity"] for r in risks if r["severity"] != "normal"}
    worst = max(open_sev, key=lambda s: SEVERITY_RANK[s]) if open_sev else "normal"
    limitations = []

    if "critical" in open_sev:
        return {**base, "suitability": "unsuitable",
                "recommended_application": "recycling",
                "limitations": ["Critical screening indicator present — route to "
                                "recycling assessment unless cleared by inspection."],
                "detail": {"worst_open_risk": worst, "soh": soh}}

    thermal_flag = any(r["category"] == "thermal" and r["severity"] in ("high", "moderate")
                       for r in risks)
    if thermal_flag:
        limitations.append("Thermal stress events in history — derate power limits "
                           "and require thermal inspection.")
    if usage.get("fast_charging_share") and usage["fast_charging_share"] > 0.5:
        limitations.append("Heavy fast-charging history — verify impedance growth.")

    recommended = None
    for app, cfg in APPLICATION_THRESHOLDS.items():
        if soh >= cfg["min_soh"] and worst not in cfg["blocked_by"]:
            recommended = app
            break

    if recommended is None:
        return {**base, "suitability": "unsuitable",
                "recommended_application": "recycling",
                "limitations": limitations + [
                    f"SOH {soh:.1f}% below minimum threshold for all supported applications."],
                "detail": {"soh": soh, "worst_open_risk": worst}}

    suitability = "conditional" if (limitations or worst in ("high", "moderate")) else "suitable"
    usable = round(battery.nominal_capacity_kwh * soh / 100.0, 2)
    return {
        **base,
        "suitability": suitability,
        "recommended_application": recommended,
        "estimated_usable_capacity_kwh": usable,
        "limitations": limitations or ["Standard derating for second-life duty applies."],
        "detail": {
            "soh": soh, "worst_open_risk": worst,
            "thresholds_applied": {
                "min_soh": APPLICATION_THRESHOLDS[recommended]["min_soh"],
                "blocked_by": sorted(APPLICATION_THRESHOLDS[recommended]["blocked_by"]),
            },
            "note": "Recommendation is a screening result; deployment requires "
                    "safety and engineering validation.",
        },
    }
