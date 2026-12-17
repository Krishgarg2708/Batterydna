"""Reports — JSON and CSV exports of assessment results."""
import csv
import io
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.batteries import get_battery_or_404
from app.authentication import get_current_user
from app.database import get_db
from app.models import HealthAssessment, User
from app.services.assessment import run_full_assessment

router = APIRouter(prefix="/api/reports", tags=["reports"])

LIMITATIONS = [
    "Assessments combine measured, BMS-reported, and model-estimated values; "
    "provenance labels identify each.",
    "Risk findings are screening indicators, not confirmed safety conditions.",
    "Valuation is an estimated range, not a guaranteed price.",
    "Warranty evaluation is preliminary; the manufacturer decides claims.",
    "Second-life recommendations require engineering and safety validation.",
]


@router.get("/battery/{battery_id}/full")
def full_report(battery_id: str, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    b = get_battery_or_404(db, user, battery_id)
    assessment = run_full_assessment(db, b)
    return {
        "report_type": "Battery Health & Lifecycle Assessment",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "battery": {
            "batterydna_id": b.id, "serial_number": b.serial_number,
            "manufacturer": b.manufacturer, "model": b.model,
            "chemistry": b.chemistry.value,
            "nominal_capacity_kwh": b.nominal_capacity_kwh,
            "nominal_voltage": b.nominal_voltage,
            "is_demo": b.is_demo,
        },
        "assessment": assessment,
        "limitations": LIMITATIONS,
    }


@router.get("/battery/{battery_id}/soh-history.csv")
def soh_history_csv(battery_id: str, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    b = get_battery_or_404(db, user, battery_id)
    rows = (db.query(HealthAssessment)
            .filter(HealthAssessment.battery_id == b.id)
            .order_by(HealthAssessment.assessed_at.asc()).all())
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["assessed_at", "soh_percent", "estimated_capacity_kwh",
                "confidence", "model_version", "source"])
    for r in rows:
        w.writerow([r.assessed_at.isoformat(), r.soh_percent,
                    r.estimated_capacity_kwh, r.confidence,
                    r.model_version, r.source.value])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition":
                                      f"attachment; filename=soh_{b.serial_number}.csv"})
