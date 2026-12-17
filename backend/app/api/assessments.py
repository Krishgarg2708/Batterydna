from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.batteries import get_battery_or_404
from app.authentication import get_current_user
from app.battery_engine.rul_prediction import SCENARIOS
from app.database import get_db
from app.models import (
    HealthAssessment,
    RiskAssessment,
    RULPrediction,
    SecondLifeAssessment,
    User,
    ValuationAssessment,
)
from app.schemas import (
    HealthAssessmentOut,
    RiskAssessmentOut,
    RULOut,
    SecondLifeOut,
    ValuationOut,
    WarrantyOut,
)
from app.battery_engine import soh_estimation, warranty as warranty_engine
from app.services.assessment import load_history, run_full_assessment

router = APIRouter(prefix="/api/batteries/{battery_id}", tags=["intelligence"])


@router.post("/assess")
def assess(battery_id: str, scenario: str = Query("normal"),
           db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if scenario not in SCENARIOS:
        scenario = "normal"
    b = get_battery_or_404(db, user, battery_id)
    return run_full_assessment(db, b, scenario=scenario)


@router.get("/health", response_model=list[HealthAssessmentOut])
def health_history(battery_id: str, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    b = get_battery_or_404(db, user, battery_id)
    return (db.query(HealthAssessment).filter(HealthAssessment.battery_id == b.id)
            .order_by(HealthAssessment.assessed_at.asc()).all())


@router.get("/risks", response_model=list[RiskAssessmentOut])
def risks(battery_id: str, db: Session = Depends(get_db),
          user: User = Depends(get_current_user), latest_only: bool = True):
    b = get_battery_or_404(db, user, battery_id)
    q = (db.query(RiskAssessment).filter(RiskAssessment.battery_id == b.id)
         .order_by(RiskAssessment.detected_at.desc()))
    rows = q.limit(20).all() if latest_only else q.all()
    return rows


@router.get("/rul", response_model=list[RULOut])
def rul(battery_id: str, db: Session = Depends(get_db),
        user: User = Depends(get_current_user)):
    b = get_battery_or_404(db, user, battery_id)
    return (db.query(RULPrediction).filter(RULPrediction.battery_id == b.id)
            .order_by(RULPrediction.assessed_at.desc()).limit(10).all())


@router.get("/second-life", response_model=list[SecondLifeOut])
def second_life(battery_id: str, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    b = get_battery_or_404(db, user, battery_id)
    return (db.query(SecondLifeAssessment)
            .filter(SecondLifeAssessment.battery_id == b.id)
            .order_by(SecondLifeAssessment.assessed_at.desc()).limit(5).all())


@router.get("/valuation", response_model=list[ValuationOut])
def valuation(battery_id: str, db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    b = get_battery_or_404(db, user, battery_id)
    return (db.query(ValuationAssessment)
            .filter(ValuationAssessment.battery_id == b.id)
            .order_by(ValuationAssessment.assessed_at.desc()).limit(5).all())


@router.get("/warranty", response_model=WarrantyOut)
def warranty(battery_id: str, db: Session = Depends(get_db),
             user: User = Depends(get_current_user)):
    b = get_battery_or_404(db, user, battery_id)
    measurements, sessions = load_history(db, b)
    soh = soh_estimation.estimate_soh(b, measurements, sessions)
    return warranty_engine.evaluate_warranty(b.warranty, soh)
