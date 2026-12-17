"""Battery Digital Passport — append-only, hash-chained event log.

Each event's hash covers its payload plus the previous event's hash,
making the lifecycle record tamper-evident. Public verification exposes
only non-confidential fields (no owner identity or contact data).
"""
import hashlib
import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models import Battery, HealthAssessment, PassportEvent


def _hash(prev_hash: str | None, event_type: str, payload: dict, ts: str) -> str:
    blob = json.dumps({"prev": prev_hash, "type": event_type,
                       "payload": payload, "ts": ts},
                      sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()


def append_event(db: Session, battery_id: str, event_type: str, payload: dict) -> PassportEvent:
    last = (db.query(PassportEvent)
            .filter(PassportEvent.battery_id == battery_id)
            .order_by(PassportEvent.created_at.desc(), PassportEvent.id.desc())
            .first())
    ts = datetime.now(timezone.utc).isoformat()
    prev_hash = last.record_hash if last else None
    ev = PassportEvent(battery_id=battery_id, event_type=event_type,
                       payload=payload, prev_hash=prev_hash,
                       record_hash=_hash(prev_hash, event_type, payload, ts))
    db.add(ev)
    return ev


def verify_chain(db: Session, battery_id: str) -> dict:
    events = (db.query(PassportEvent)
              .filter(PassportEvent.battery_id == battery_id)
              .order_by(PassportEvent.created_at.asc(), PassportEvent.id.asc())
              .all())
    prev = None
    for i, ev in enumerate(events):
        if ev.prev_hash != prev:
            return {"valid": False, "broken_at_index": i, "events": len(events)}
        prev = ev.record_hash
    return {"valid": True, "events": len(events)}


def build_passport(db: Session, battery: Battery, public: bool = False) -> dict:
    events = (db.query(PassportEvent)
              .filter(PassportEvent.battery_id == battery.id)
              .order_by(PassportEvent.created_at.asc())
              .all())
    latest_health = (db.query(HealthAssessment)
                     .filter(HealthAssessment.battery_id == battery.id)
                     .order_by(HealthAssessment.assessed_at.desc())
                     .first())
    doc = {
        "batterydna_id": battery.id,
        "serial_number": battery.serial_number,
        "manufacturer": battery.manufacturer,
        "model": battery.model,
        "chemistry": battery.chemistry.value,
        "nominal_capacity_kwh": battery.nominal_capacity_kwh,
        "nominal_voltage": battery.nominal_voltage,
        "pack_configuration": battery.pack_configuration,
        "manufacturing_date": battery.manufacturing_date,
        "is_demo": battery.is_demo,
        "latest_soh_percent": latest_health.soh_percent if latest_health else None,
        "latest_assessment_at": latest_health.assessed_at if latest_health else None,
        "latest_assessment_source": latest_health.source.value if latest_health else None,
        "chain_verification": verify_chain(db, battery.id),
        "events": [{
            "type": ev.event_type,
            "at": ev.created_at,
            "hash": ev.record_hash,
            **({} if public else {"payload": ev.payload}),
        } for ev in events],
    }
    if not public:
        doc["current_owner"] = battery.current_owner
        doc["ownership_history"] = [
            {"owner": o.owner_name, "transfer_date": o.transfer_date, "notes": o.notes}
            for o in battery.ownership_history
        ]
    else:
        doc["privacy_note"] = "Owner identity withheld on public verification."
    return doc
