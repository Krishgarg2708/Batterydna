from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.authentication import get_current_user
from app.database import get_db
from app.models import (
    Battery,
    HealthAssessment,
    RiskAssessment,
    RiskSeverity,
    SecondLifeAssessment,
    User,
    WarrantyClaim,
    WarrantyRecord,
)

router = APIRouter(prefix="/api/fleet", tags=["fleet"])


def _latest_health(db: Session, battery_id: str):
    return (db.query(HealthAssessment)
            .filter(HealthAssessment.battery_id == battery_id)
            .order_by(HealthAssessment.assessed_at.desc()).first())


@router.get("/dashboard")
def fleet_dashboard(db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    batteries = (db.query(Battery)
                 .filter(Battery.organization_id == user.organization_id).all())
    rows = []
    sohs, critical, inspect, second_life_ready = [], 0, 0, 0
    total_capacity = degraded_capacity = 0.0

    for b in batteries:
        h = _latest_health(db, b.id)
        worst = (db.query(RiskAssessment)
                 .filter(RiskAssessment.battery_id == b.id,
                         RiskAssessment.severity.in_(
                             [RiskSeverity.critical, RiskSeverity.high]))
                 .order_by(RiskAssessment.detected_at.desc()).first())
        sl = (db.query(SecondLifeAssessment)
              .filter(SecondLifeAssessment.battery_id == b.id)
              .order_by(SecondLifeAssessment.assessed_at.desc()).first())
        soh = h.soh_percent if h else None
        if soh is not None:
            sohs.append(soh)
            total_capacity += b.nominal_capacity_kwh
            degraded_capacity += b.nominal_capacity_kwh * (100 - soh) / 100
        if worst:
            critical += 1 if worst.severity == RiskSeverity.critical else 0
            inspect += 1
        if sl and sl.suitability in ("suitable", "conditional") and (soh or 100) < 85:
            second_life_ready += 1
        rows.append({
            "id": b.id, "serial_number": b.serial_number,
            "manufacturer": b.manufacturer, "model": b.model,
            "chemistry": b.chemistry.value, "fleet_group": b.fleet_group,
            "location": b.location, "vehicle": b.vehicle_association,
            "nominal_capacity_kwh": b.nominal_capacity_kwh,
            "soh_percent": soh,
            "confidence": h.confidence if h else None,
            "worst_open_risk": worst.severity.value if worst else "normal",
            "is_demo": b.is_demo,
        })

    claims_pending = (db.query(WarrantyClaim).join(WarrantyRecord)
                      .join(Battery)
                      .filter(Battery.organization_id == user.organization_id,
                              WarrantyClaim.status.in_(["submitted", "under_review"]))
                      .count())
    return {
        "kpis": {
            "total_batteries": len(batteries),
            "actively_monitored": len(sohs),
            "avg_fleet_soh": round(sum(sohs) / len(sohs), 1) if sohs else None,
            "requiring_inspection": inspect,
            "critical_risk": critical,
            "total_energy_capacity_kwh": round(total_capacity, 1),
            "estimated_degraded_capacity_kwh": round(degraded_capacity, 1),
            "second_life_candidates": second_life_ready,
            "warranty_claims_pending": claims_pending,
        },
        "batteries": rows,
    }
