"""Battery Risk Assessment Engine.

All outputs are SCREENING INDICATORS, not confirmed safety conditions.
Battery safety decisions require validated engineering limits, BMS
protections, and qualified physical inspection.
"""
MODEL_VERSION = "risk-rules-1.0"

THERMAL_WARN_C = 45.0
THERMAL_CRITICAL_C = 55.0
CELL_IMBALANCE_WARN_V = 0.10
CELL_IMBALANCE_CRITICAL_V = 0.25
RAPID_FADE_PCT_PER_MONTH = 1.0


def assess_risks(battery, measurements: list, soh_result: dict) -> list[dict]:
    findings: list[dict] = []

    def add(category, severity, title, description, evidence, action, confidence=0.7):
        findings.append({
            "category": category, "severity": severity, "title": title,
            "description": description, "supporting_evidence": evidence,
            "methodology": MODEL_VERSION, "model_confidence": confidence,
            "recommended_action": action, "is_screening_indicator": True,
        })

    temps = [(m.timestamp, m.max_cell_temp_c or m.temperature_c)
             for m in measurements if (m.max_cell_temp_c or m.temperature_c) is not None]
    if temps:
        peak_ts, peak = max(temps, key=lambda t: t[1])
        if peak >= THERMAL_CRITICAL_C:
            add("thermal", "critical", "Critical thermal excursion",
                f"Peak recorded cell temperature {peak:.1f} °C exceeds {THERMAL_CRITICAL_C} °C.",
                {"peak_temp_c": peak, "timestamp": str(peak_ts)},
                "Remove from service pending qualified physical inspection.", 0.85)
        elif peak >= THERMAL_WARN_C:
            add("thermal", "moderate", "Elevated thermal exposure",
                f"Peak recorded temperature {peak:.1f} °C exceeds {THERMAL_WARN_C} °C warning threshold.",
                {"peak_temp_c": peak, "timestamp": str(peak_ts)},
                "Review cooling and operating environment; monitor closely.")

    imb = [(m.timestamp, m.max_cell_voltage - m.min_cell_voltage)
           for m in measurements
           if m.max_cell_voltage is not None and m.min_cell_voltage is not None]
    if imb:
        ts, worst = max(imb, key=lambda t: t[1])
        if worst >= CELL_IMBALANCE_CRITICAL_V:
            add("electrical", "high", "Severe cell voltage imbalance",
                f"Cell voltage spread of {worst*1000:.0f} mV recorded.",
                {"max_spread_v": round(worst, 3), "timestamp": str(ts)},
                "Schedule cell-level diagnostic and balancing inspection.", 0.8)
        elif worst >= CELL_IMBALANCE_WARN_V:
            add("electrical", "moderate", "Cell voltage imbalance",
                f"Cell voltage spread of {worst*1000:.0f} mV recorded.",
                {"max_spread_v": round(worst, 3), "timestamp": str(ts)},
                "Monitor balance trend; inspect if spread grows.")

    faults = [c for m in measurements for c in (m.fault_codes or [])]
    if faults:
        uniq = sorted(set(faults))
        add("operational", "high" if len(uniq) > 2 else "moderate",
            "BMS fault indicators recorded",
            f"{len(faults)} fault events across codes: {', '.join(uniq[:8])}.",
            {"fault_codes": uniq, "event_count": len(faults)},
            "Review BMS diagnostics with manufacturer tooling.")

    rate = soh_result.get("degradation_rate_pct_per_month")
    if rate is not None and rate >= RAPID_FADE_PCT_PER_MONTH:
        add("degradation", "high", "Rapid capacity fade",
            f"Estimated fade of {rate:.2f} % SOH/month exceeds the "
            f"{RAPID_FADE_PCT_PER_MONTH}%/month abnormal-degradation threshold.",
            {"fade_pct_per_month": rate},
            "Compare against cohort; investigate usage and thermal history.", 0.75)

    soh = soh_result.get("soh_percent")
    if soh is not None and soh < 70:
        add("performance", "moderate", "SOH below 70%",
            f"Estimated SOH {soh:.1f}% is below the common EV end-of-first-life threshold.",
            {"soh_percent": soh},
            "Evaluate for second-life application or replacement.")

    if not findings:
        findings.append({
            "category": "operational", "severity": "normal",
            "title": "No abnormal indicators detected",
            "description": "No screening thresholds exceeded in the available record. "
                           "A low risk score is not a safety guarantee.",
            "supporting_evidence": {"measurements_reviewed": len(measurements)},
            "methodology": MODEL_VERSION, "model_confidence": 0.6,
            "recommended_action": "Continue routine monitoring.",
            "is_screening_indicator": True,
        })
    return findings
