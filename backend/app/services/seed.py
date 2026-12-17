"""Demo environment — four fictional batteries with simulated histories.

All measurements are labelled `simulated` and batteries flagged is_demo.
Synthetic data demonstrates the platform; it is NOT evidence of real-world
prediction accuracy.
"""
import math
import random
from datetime import datetime, timedelta, timezone

from app.authentication import hash_password
from app.database import Base, SessionLocal, engine
from app.models import (
    Battery,
    ChargingSession,
    Chemistry,
    Measurement,
    Organization,
    OwnershipRecord,
    Role,
    User,
    ValueSource,
    WarrantyRecord,
)
from app.services.assessment import run_full_assessment
from app.services.passport import append_event

DEMO_EMAIL = "demo@batterydna.io"
DEMO_PASSWORD = "demo12345"


def _simulate_history(db, battery: Battery, months: int, start_soh: float,
                      fade_per_month: float, cell_count: int,
                      fast_charge_prob: float, hot_climate: bool,
                      thermal_event: bool = False, imbalance: bool = False,
                      seed: int = 7):
    rng = random.Random(seed)
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=int(months * 30.44))
    soh = start_soh
    cycle = 0.0
    nominal_cell_v = battery.nominal_voltage / cell_count

    for day in range(0, int(months * 30.44), 3):   # a point every 3 days
        ts = start + timedelta(days=day, hours=rng.randint(0, 23))
        soh = start_soh - fade_per_month * (day / 30.44) + rng.uniform(-0.3, 0.3)
        soc = rng.uniform(15, 95)
        season = 6 * math.sin(day / 365 * 2 * math.pi)
        temp = (32 if hot_climate else 22) + season + rng.uniform(-3, 5)
        cell_v = nominal_cell_v * (0.92 + soc / 100 * 0.14)
        spread = rng.uniform(0.005, 0.03)
        if imbalance and day > months * 30.44 * 0.6:
            spread = rng.uniform(0.08, 0.16)
        max_t = temp + rng.uniform(1, 4)
        faults = []
        if thermal_event and abs(day - int(months * 30.44 * 0.7)) < 3:
            max_t = rng.uniform(52, 58)
            faults = ["OVER_TEMP"]
        db.add(Measurement(
            battery_id=battery.id, timestamp=ts, source=ValueSource.simulated,
            pack_voltage=round(cell_v * cell_count, 1),
            pack_current=round(rng.uniform(-120, 120), 1),
            soc_percent=round(soc, 1), temperature_c=round(temp, 1),
            max_cell_temp_c=round(max_t, 1),
            min_cell_voltage=round(cell_v - spread / 2, 3),
            max_cell_voltage=round(cell_v + spread / 2, 3),
            internal_resistance_mohm=round(45 * (100 / max(soh, 40)) ** 1.6
                                           + rng.uniform(-2, 2), 2),
            bms_reported_soh=round(soh, 1),
            cycle_count=round(cycle, 1), fault_codes=faults,
        ))
        # charging sessions between measurement days
        for _ in range(rng.randint(1, 3)):
            fast = rng.random() < fast_charge_prob
            s0 = rng.uniform(5, 50)
            s1 = rng.uniform(max(s0 + 20, 70), 100)
            energy = battery.nominal_capacity_kwh * (s1 - s0) / 100 * (soh / 100)
            dur = energy / (battery.nominal_capacity_kwh * (1.2 if fast else 0.25))
            st = ts + timedelta(hours=rng.uniform(1, 40))
            db.add(ChargingSession(
                battery_id=battery.id, start_time=st,
                end_time=st + timedelta(hours=max(dur, 0.2)),
                start_soc=round(s0, 1), end_soc=round(s1, 1),
                energy_kwh=round(energy, 2),
                avg_power_kw=round(energy / max(dur, 0.2), 1),
                avg_temperature_c=round(temp + (6 if fast else 2), 1),
                charging_type="DC" if fast else "AC", is_fast_charge=fast,
                source=ValueSource.simulated,
            ))
            cycle += (s1 - s0) / 100


def seed_demo():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(User).filter(User.email == DEMO_EMAIL).first():
            return
        org = Organization(name="Demo Fleet Co", org_type="fleet_operator")
        db.add(org)
        db.flush()
        db.add(User(organization_id=org.id, email=DEMO_EMAIL,
                    full_name="Demo Analyst",
                    hashed_password=hash_password(DEMO_PASSWORD),
                    role=Role.platform_admin))

        now = datetime.now(timezone.utc)
        specs = [
            dict(name="Electric Scooter Battery",
                 b=Battery(organization_id=org.id, serial_number="SCTR-2024-0117",
                           manufacturer="VoltRide", model="VR-2.5", chemistry=Chemistry.LFP,
                           nominal_capacity_kwh=2.5, nominal_voltage=60, cell_count=16,
                           pack_configuration="16S4P",
                           manufacturing_date=now - timedelta(days=700),
                           vehicle_association="Scooter S-88",
                           fleet_group="Two-Wheelers", location="Pune",
                           current_owner="Demo Fleet Co", is_demo=True),
                 months=22, start_soh=99, fade=0.28, cells=16,
                 fast=0.15, hot=True, thermal=False, imb=False, seed=11),
            dict(name="Electric Car Battery",
                 b=Battery(organization_id=org.id, serial_number="EVC-2023-5521",
                           manufacturer="Electra Motors", model="EM-64", chemistry=Chemistry.NMC,
                           nominal_capacity_kwh=64, nominal_voltage=400, cell_count=96,
                           pack_configuration="96S4P",
                           manufacturing_date=now - timedelta(days=1000),
                           vehicle_association="EV Sedan #204",
                           fleet_group="Passenger EVs", location="Mumbai",
                           current_owner="Demo Fleet Co", is_demo=True),
                 months=32, start_soh=100, fade=0.35, cells=96,
                 fast=0.55, hot=True, thermal=False, imb=False, seed=23),
            dict(name="Industrial Energy Storage Battery",
                 b=Battery(organization_id=org.id, serial_number="ESS-2021-0031",
                           manufacturer="GridCell", model="GC-215", chemistry=Chemistry.LFP,
                           nominal_capacity_kwh=215, nominal_voltage=768, cell_count=240,
                           pack_configuration="240S2P",
                           manufacturing_date=now - timedelta(days=1700),
                           vehicle_association="BESS Container 3",
                           fleet_group="Stationary Storage", location="Nagpur",
                           current_owner="Demo Fleet Co", is_demo=True),
                 months=54, start_soh=100, fade=0.22, cells=240,
                 fast=0.05, hot=False, thermal=False, imb=False, seed=31),
            dict(name="Used EV Battery",
                 b=Battery(organization_id=org.id, serial_number="EVU-2019-8810",
                           manufacturer="Electra Motors", model="EM-40", chemistry=Chemistry.NMC,
                           nominal_capacity_kwh=40, nominal_voltage=355, cell_count=88,
                           pack_configuration="88S3P",
                           manufacturing_date=now - timedelta(days=2500),
                           vehicle_association="Retired EV #071",
                           fleet_group="Second-Life Candidates", location="Lucknow",
                           current_owner="Demo Fleet Co", is_demo=True),
                 months=80, start_soh=100, fade=0.36, cells=88,
                 fast=0.6, hot=True, thermal=True, imb=True, seed=47),
        ]
        for s in specs:
            db.add(s["b"])
        db.flush()
        for s in specs:
            b = s["b"]
            append_event(db, b.id, "registration", {
                "manufacturer": b.manufacturer, "model": b.model,
                "chemistry": b.chemistry.value, "demo": True,
                "note": "Simulated demo battery",
            })
            db.add(OwnershipRecord(battery_id=b.id, owner_name="Demo Fleet Co",
                                   notes="Demo registration"))
            db.add(WarrantyRecord(
                battery_id=b.id,
                warranty_start=b.manufacturing_date,
                warranty_end=b.manufacturing_date + timedelta(days=8 * 365),
                coverage="8 years / 70% capacity retention (simulated terms)",
                capacity_retention_threshold=70.0))
            _simulate_history(db, b, months=s["months"], start_soh=s["start_soh"],
                              fade_per_month=s["fade"], cell_count=s["cells"],
                              fast_charge_prob=s["fast"], hot_climate=s["hot"],
                              thermal_event=s["thermal"], imbalance=s["imb"],
                              seed=s["seed"])
        db.commit()

        # Run an initial assessment on each demo battery
        for s in specs:
            run_full_assessment(db, s["b"])
        print(f"Seeded demo environment: {len(specs)} simulated batteries. "
              f"Login {DEMO_EMAIL} / {DEMO_PASSWORD}")
    finally:
        db.close()


if __name__ == "__main__":
    seed_demo()
