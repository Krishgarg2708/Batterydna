"""Assessment orchestration — runs the full intelligence pipeline for a battery
and persists results with provenance and model versions."""
from sqlalchemy.orm import Session

from app.battery_engine import (  # noqa
    charging_analytics,
    intelligence_score,
    risk_assessment,
    rul_prediction,
    second_life,
    soh_estimation,
    valuation,
    warranty as warranty_engine,
)
from app.models import (
    Battery,
    ChargingSession,
    HealthAssessment,
    Measurement,
    RiskAssessment,
    RULPrediction,
    SecondLifeAssessment,
    ValuationAssessment,
    ValueSource,
)
from app.services.passport import append_event


def load_history(db: Session, battery: Battery):
    measurements = (db.query(Measurement)
                    .filter(Measurement.battery_id == battery.id)
                    .order_by(Measurement.timestamp.asc()).all())
    sessions = (db.query(ChargingSession)
                .filter(ChargingSession.battery_id == battery.id)
                .order_by(ChargingSession.start_time.asc()).all())
    return measurements, sessions


def run_full_assessment(db: Session, battery: Battery, scenario: str = "normal") -> dict:
    measurements, sessions = load_history(db, battery)

    soh = soh_estimation.estimate_soh(battery, measurements, sessions)
    usage = charging_analytics.usage_analytics(battery, measurements, sessions)
    risks = risk_assessment.assess_risks(battery, measurements, soh)
    rul = rul_prediction.estimate_rul(soh, scenario=scenario)
    sl = second_life.assess_second_life(battery, soh, risks, usage)

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    w = battery.warranty
    w_end = w.warranty_end if w else None
    if w_end is not None and w_end.tzinfo is None:
        w_end = w_end.replace(tzinfo=timezone.utc)
    warranty_active = bool(w_end and w_end > now)
    val = valuation.estimate_value(battery, soh, rul, sl, warranty_active)
    score = intelligence_score.intelligence_score(soh, risks, usage)

    source = ValueSource.simulated if battery.is_demo else ValueSource.model_estimated

    persisted = {}
    if not soh.get("insufficient_data"):
        ha = HealthAssessment(
            battery_id=battery.id,
            soh_percent=soh["soh_percent"],
            estimated_capacity_kwh=soh.get("estimated_capacity_kwh"),
            capacity_fade_percent=soh.get("capacity_fade_percent"),
            equivalent_full_cycles=soh.get("equivalent_full_cycles"),
            degradation_rate_pct_per_month=soh.get("degradation_rate_pct_per_month"),
            confidence=soh["confidence"],
            methodology=soh["methodology"],
            model_version=soh["model_version"],
            source=source,
            detail={"signals": soh.get("signals"),
                    "confidence_components": soh.get("confidence_components")},
        )
        db.add(ha)
        persisted["health_assessment"] = ha

    for r in risks:
        db.add(RiskAssessment(battery_id=battery.id, **r))

    db.add(RULPrediction(
        battery_id=battery.id, scenario=scenario,
        estimated_months_remaining=rul.get("estimated_months_remaining"),
        lower_bound_months=rul.get("lower_bound_months"),
        upper_bound_months=rul.get("upper_bound_months"),
        confidence=rul.get("confidence"),
        eol_threshold_soh=rul.get("eol_threshold_soh", 70.0),
        key_factors=rul.get("key_factors", []),
        model_version=rul.get("model_version"),
        insufficient_data=rul.get("insufficient_data", False),
    ))
    db.add(SecondLifeAssessment(
        battery_id=battery.id,
        recommended_application=sl.get("recommended_application"),
        suitability=sl.get("suitability"),
        estimated_usable_capacity_kwh=sl.get("estimated_usable_capacity_kwh"),
        limitations=sl.get("limitations", []),
        required_inspection=sl.get("required_inspection", []),
        detail=sl.get("detail", {}),
    ))
    db.add(ValuationAssessment(
        battery_id=battery.id,
        value_low=val.get("value_low"), value_high=val.get("value_high"),
        currency=val.get("currency", "USD"),
        condition_grade=val.get("condition_grade"),
        confidence=val.get("confidence"), factors=val.get("factors", {}),
    ))

    append_event(db, battery.id, "assessment",
                 {"soh_percent": soh.get("soh_percent"),
                  "confidence": soh.get("confidence"),
                  "model_version": soh.get("model_version"),
                  "source": source.value})
    db.commit()

    return {
        "battery_id": battery.id,
        "is_demo": battery.is_demo,
        "value_provenance": source.value,
        "soh": soh,
        "usage": usage,
        "risks": risks,
        "rul": rul,
        "second_life": sl,
        "valuation": val,
        "intelligence_score": score,
    }
