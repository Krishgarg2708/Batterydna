"""Remaining Useful Life estimation.

Projects months until SOH reaches the end-of-life threshold using the
observed degradation rate (preferred) or the chemistry fade model, with
scenario multipliers. Refuses to give precise predictions when the
historical record is insufficient.
"""
MODEL_VERSION = "rul-linear-1.0"

SCENARIOS = {
    "normal": 1.0,
    "heavy_usage": 1.6,
    "reduced_charging_stress": 0.75,
    "high_temperature": 1.5,
}


def estimate_rul(soh_result: dict, scenario: str = "normal",
                 eol_threshold: float = 70.0) -> dict:
    mult = SCENARIOS.get(scenario, 1.0)
    soh = soh_result.get("soh_percent")
    rate = soh_result.get("degradation_rate_pct_per_month")
    conf = soh_result.get("confidence", 0.0)

    if soh is None:
        return {"insufficient_data": True, "scenario": scenario,
                "eol_threshold_soh": eol_threshold, "model_version": MODEL_VERSION,
                "key_factors": ["No measurement history available."]}

    factors = [f"Current estimated SOH {soh:.1f}%",
               f"Scenario: {scenario} (stress multiplier ×{mult})"]

    if rate is None or rate <= 0:
        # Fall back to chemistry model only if we at least know fade so far
        fade_so_far = 100.0 - soh
        age = (soh_result.get("signals") or {}).get("age_months") or 0
        if age > 3 and fade_so_far > 0.5:
            rate = fade_so_far / age
            factors.append(f"Fade rate inferred from lifetime average "
                           f"({rate:.3f} %/month over {age:.0f} months)")
        else:
            return {"insufficient_data": True, "scenario": scenario,
                    "eol_threshold_soh": eol_threshold, "model_version": MODEL_VERSION,
                    "key_factors": factors + [
                        "Insufficient validated history to estimate a degradation "
                        "trend — BatteryDNA does not generate precise lifetime "
                        "predictions without it."]}
    else:
        factors.append(f"Observed degradation trend {rate:.3f} %/month")

    effective_rate = rate * mult
    headroom = soh - eol_threshold
    if headroom <= 0:
        months = 0.0
    else:
        months = headroom / effective_rate if effective_rate > 0 else None

    if months is None:
        return {"insufficient_data": True, "scenario": scenario,
                "eol_threshold_soh": eol_threshold, "model_version": MODEL_VERSION,
                "key_factors": factors}

    # interval widens as confidence drops
    spread = 0.25 + (1 - conf) * 0.5
    return {
        "insufficient_data": False,
        "scenario": scenario,
        "estimated_months_remaining": round(months, 1),
        "lower_bound_months": round(months * (1 - spread), 1),
        "upper_bound_months": round(months * (1 + spread), 1),
        "confidence": round(conf, 2),
        "eol_threshold_soh": eol_threshold,
        "key_factors": factors,
        "model_version": MODEL_VERSION,
    }
