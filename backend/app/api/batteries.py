from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.authentication import get_current_user
from app.database import get_db
from app.models import (
    AuditLog,
    Battery,
    ChargingSession,
    Measurement,
    OwnershipRecord,
    User,
    WarrantyRecord,
)
from app.schemas import (
    BatteryCreate,
    BatteryOut,
    ChargingSessionIn,
    ChargingSessionOut,
    MeasurementIn,
)
from app.services.passport import append_event

router = APIRouter(prefix="/api/batteries", tags=["batteries"])


def get_battery_or_404(db: Session, user: User, battery_id: str) -> Battery:
    b = (db.query(Battery)
         .filter(Battery.id == battery_id,
                 Battery.organization_id == user.organization_id)
         .first())
    if not b:
        raise HTTPException(status_code=404, detail="Battery not found")
    return b


@router.post("", response_model=BatteryOut, status_code=201)
def register_battery(body: BatteryCreate, db: Session = Depends(get_db),
                     user: User = Depends(get_current_user)):
    b = Battery(organization_id=user.organization_id, **body.model_dump())
    db.add(b)
    db.flush()
    if body.current_owner:
        db.add(OwnershipRecord(battery_id=b.id, owner_name=body.current_owner,
                               notes="Initial registration"))
    append_event(db, b.id, "registration", {
        "manufacturer": b.manufacturer, "model": b.model,
        "chemistry": b.chemistry.value, "serial_number": b.serial_number,
        "nominal_capacity_kwh": b.nominal_capacity_kwh,
    })
    db.add(AuditLog(organization_id=user.organization_id, user_id=user.id,
                    action="battery.register", entity_type="battery", entity_id=b.id))
    db.commit()
    db.refresh(b)
    return b


@router.get("", response_model=list[BatteryOut])
def list_batteries(db: Session = Depends(get_db), user: User = Depends(get_current_user),
                   chemistry: str | None = None, fleet_group: str | None = None,
                   manufacturer: str | None = None):
    q = db.query(Battery).filter(Battery.organization_id == user.organization_id)
    if chemistry:
        q = q.filter(Battery.chemistry == chemistry)
    if fleet_group:
        q = q.filter(Battery.fleet_group == fleet_group)
    if manufacturer:
        q = q.filter(Battery.manufacturer == manufacturer)
    return q.order_by(Battery.created_at.desc()).all()


@router.get("/{battery_id}", response_model=BatteryOut)
def get_battery(battery_id: str, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    return get_battery_or_404(db, user, battery_id)


@router.post("/{battery_id}/measurements", status_code=201)
def ingest_measurements(battery_id: str, body: list[MeasurementIn],
                        db: Session = Depends(get_db),
                        user: User = Depends(get_current_user)):
    b = get_battery_or_404(db, user, battery_id)
    rejected = []
    accepted = 0
    for i, m in enumerate(body):
        if m.soc_percent is not None and not (0 <= m.soc_percent <= 100):
            rejected.append({"index": i, "reason": "SOC out of range"})
            continue
        db.add(Measurement(battery_id=b.id, **m.model_dump()))
        accepted += 1
    db.commit()
    return {"accepted": accepted, "rejected": rejected}


@router.get("/{battery_id}/measurements")
def list_measurements(battery_id: str, db: Session = Depends(get_db),
                      user: User = Depends(get_current_user),
                      limit: int = Query(500, le=5000)):
    b = get_battery_or_404(db, user, battery_id)
    rows = (db.query(Measurement).filter(Measurement.battery_id == b.id)
            .order_by(Measurement.timestamp.desc()).limit(limit).all())
    rows.reverse()
    return [{
        "timestamp": m.timestamp, "source": m.source.value,
        "pack_voltage": m.pack_voltage, "pack_current": m.pack_current,
        "soc_percent": m.soc_percent, "temperature_c": m.temperature_c,
        "max_cell_temp_c": m.max_cell_temp_c,
        "min_cell_voltage": m.min_cell_voltage, "max_cell_voltage": m.max_cell_voltage,
        "internal_resistance_mohm": m.internal_resistance_mohm,
        "bms_reported_soh": m.bms_reported_soh, "fault_codes": m.fault_codes,
    } for m in rows]


@router.post("/{battery_id}/charging-sessions", status_code=201)
def add_charging_session(battery_id: str, body: ChargingSessionIn,
                         db: Session = Depends(get_db),
                         user: User = Depends(get_current_user)):
    b = get_battery_or_404(db, user, battery_id)
    s = ChargingSession(battery_id=b.id, **body.model_dump())
    db.add(s)
    db.commit()
    return {"id": s.id}


@router.get("/{battery_id}/charging-sessions", response_model=list[ChargingSessionOut])
def list_charging_sessions(battery_id: str, db: Session = Depends(get_db),
                           user: User = Depends(get_current_user),
                           limit: int = Query(200, le=2000)):
    b = get_battery_or_404(db, user, battery_id)
    rows = (db.query(ChargingSession).filter(ChargingSession.battery_id == b.id)
            .order_by(ChargingSession.start_time.desc()).limit(limit).all())
    rows.reverse()
    return rows


@router.post("/{battery_id}/transfer-ownership")
def transfer_ownership(battery_id: str, new_owner: str,
                       db: Session = Depends(get_db),
                       user: User = Depends(get_current_user)):
    b = get_battery_or_404(db, user, battery_id)
    prev = b.current_owner
    b.current_owner = new_owner
    db.add(OwnershipRecord(battery_id=b.id, owner_name=new_owner,
                           notes=f"Transferred from {prev or 'unknown'}"))
    append_event(db, b.id, "ownership_transfer", {"note": "ownership transferred"})
    db.add(AuditLog(organization_id=user.organization_id, user_id=user.id,
                    action="battery.transfer", entity_type="battery", entity_id=b.id))
    db.commit()
    return {"status": "ok", "current_owner": new_owner}


@router.put("/{battery_id}/warranty")
def set_warranty(battery_id: str, body: dict, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    b = get_battery_or_404(db, user, battery_id)
    from datetime import datetime
    w = b.warranty or WarrantyRecord(battery_id=b.id)
    for f in ("coverage",):
        if f in body:
            setattr(w, f, body[f])
    for f in ("warranty_start", "warranty_end"):
        if body.get(f):
            setattr(w, f, datetime.fromisoformat(body[f]))
    if body.get("capacity_retention_threshold"):
        w.capacity_retention_threshold = float(body["capacity_retention_threshold"])
    db.add(w)
    append_event(db, b.id, "warranty_update", {"coverage": w.coverage})
    db.commit()
    return {"status": "ok"}
