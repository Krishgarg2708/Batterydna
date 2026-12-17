from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.batteries import get_battery_or_404
from app.authentication import get_current_user
from app.database import get_db
from app.models import Battery, User
from app.services.passport import build_passport, verify_chain

router = APIRouter(tags=["passport"])


@router.get("/api/batteries/{battery_id}/passport")
def passport(battery_id: str, db: Session = Depends(get_db),
             user: User = Depends(get_current_user)):
    b = get_battery_or_404(db, user, battery_id)
    return build_passport(db, b, public=False)


@router.get("/api/batteries/{battery_id}/passport/verify")
def verify(battery_id: str, db: Session = Depends(get_db),
           user: User = Depends(get_current_user)):
    get_battery_or_404(db, user, battery_id)
    return verify_chain(db, battery_id)


@router.get("/api/public/passport/{battery_id}")
def public_passport(battery_id: str, db: Session = Depends(get_db)):
    """Public verification page (QR-code target). No auth; owner identity and
    confidential payloads are withheld."""
    b = db.query(Battery).filter(Battery.id == battery_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Battery not found")
    return build_passport(db, b, public=True)
