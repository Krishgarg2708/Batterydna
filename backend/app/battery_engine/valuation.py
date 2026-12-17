"""Resale & valuation intelligence — explainable, never a guaranteed price."""
BASE_PRICE_PER_KWH_USD = {
    "LFP": 95.0, "NMC": 110.0, "NCA": 110.0,
    "LI_ION": 100.0, "LEAD_ACID": 35.0, "OTHER": 90.0,
}
DISCLAIMER = ("Estimated value range from an explainable model using configurable "
              "market inputs. Not a guaranteed selling price.")


def estimate_value(battery, soh_result: dict, rul: dict, second_life: dict,
                   warranty_active: bool) -> dict:
    soh = soh_result.get("soh_percent")
    chem = battery.chemistry.value if hasattr(battery.chemistry, "value") else str(battery.chemistry)
    base = BASE_PRICE_PER_KWH_USD.get(chem, 90.0) * battery.nominal_capacity_kwh

    if soh is None:
        return {"value_low": None, "value_high": None, "condition_grade": "unrated",
                "confidence": 0.0, "disclaimer": DISCLAIMER,
                "factors": {"reason": "No health data — valuation requires an assessment."}}

    health_factor = (soh / 100.0) ** 1.6          # value falls faster than capacity
    grade = ("A" if soh >= 90 else "B" if soh >= 80 else
             "C" if soh >= 70 else "D" if soh >= 60 else "E")

    sl = second_life.get("suitability")
    sl_factor = {"suitable": 1.0, "conditional": 0.85,
                 "needs_inspection": 0.7, "unsuitable": 0.45}.get(sl, 0.8)
    warranty_factor = 1.08 if warranty_active else 1.0
    rul_months = rul.get("estimated_months_remaining")
    rul_factor = min(1.0, 0.6 + (rul_months or 0) / 120.0) if not rul.get("insufficient_data") else 0.8

    mid = base * health_factor * sl_factor * warranty_factor * rul_factor
    conf = soh_result.get("confidence", 0.3)
    spread = 0.15 + (1 - conf) * 0.25
    return {
        "value_low": round(mid * (1 - spread), 0),
        "value_high": round(mid * (1 + spread), 0),
        "currency": "USD",
        "condition_grade": grade,
        "confidence": round(conf, 2),
        "disclaimer": DISCLAIMER,
        "factors": {
            "base_value_usd": round(base, 0),
            "price_per_kwh_input": BASE_PRICE_PER_KWH_USD.get(chem, 90.0),
            "health_factor": round(health_factor, 3),
            "second_life_factor": sl_factor,
            "warranty_factor": warranty_factor,
            "rul_factor": round(rul_factor, 3),
            "soh_percent": soh,
        },
    }
