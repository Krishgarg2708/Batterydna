"""BatteryDNA core data model.

Design principles (per platform requirements):
- UUID primary keys, org-level isolation, timestamps everywhere.
- Original measurements preserved separately from derived/estimated values.
- Every estimate carries provenance (source label) and model version.
"""
import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


def uid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------- enums

class Role(str, enum.Enum):
    platform_admin = "platform_admin"
    manufacturer = "manufacturer"
    fleet_operator = "fleet_operator"
    recycler = "recycler"
    analyst = "analyst"
    auditor = "auditor"
    owner = "owner"


class Chemistry(str, enum.Enum):
    LFP = "LFP"
    NMC = "NMC"
    NCA = "NCA"
    LI_ION = "LI_ION"
    LEAD_ACID = "LEAD_ACID"
    OTHER = "OTHER"


class ValueSource(str, enum.Enum):
    """Provenance label — never mix measured and estimated values."""
    measured = "measured"            # laboratory / direct measurement
    bms_reported = "bms_reported"    # reported by battery management system
    model_estimated = "model_estimated"
    manufacturer_reported = "manufacturer_reported"
    simulated = "simulated"          # demo environment only


class RiskSeverity(str, enum.Enum):
    critical = "critical"
    high = "high"
    moderate = "moderate"
    low = "low"
    normal = "normal"


class RiskCategory(str, enum.Enum):
    thermal = "thermal"
    electrical = "electrical"
    degradation = "degradation"
    performance = "performance"
    operational = "operational"


class SecondLifeApplication(str, enum.Enum):
    residential_storage = "residential_storage"
    commercial_storage = "commercial_storage"
    solar_storage = "solar_storage"
    backup_power = "backup_power"
    industrial_storage = "industrial_storage"
    continued_ev_use = "continued_ev_use"
    recycling = "recycling"


# ---------------------------------------------------------------- tenancy

class Organization(Base):
    __tablename__ = "organizations"
    id = Column(String, primary_key=True, default=uid)
    name = Column(String, nullable=False, unique=True)
    org_type = Column(String, nullable=False, default="fleet_operator")
    created_at = Column(DateTime, default=utcnow)

    users = relationship("User", back_populates="organization")
    batteries = relationship("Battery", back_populates="organization")


class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=uid)
    organization_id = Column(String, ForeignKey("organizations.id"), nullable=False, index=True)
    email = Column(String, nullable=False, unique=True, index=True)
    full_name = Column(String, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(Enum(Role), nullable=False, default=Role.analyst)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)

    organization = relationship("Organization", back_populates="users")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(String, primary_key=True, default=uid)
    organization_id = Column(String, index=True)
    user_id = Column(String, index=True)
    action = Column(String, nullable=False)
    entity_type = Column(String)
    entity_id = Column(String, index=True)
    detail = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow, index=True)


# ---------------------------------------------------------------- battery identity

class Battery(Base):
    __tablename__ = "batteries"
    id = Column(String, primary_key=True, default=uid)  # BatteryDNA ID
    organization_id = Column(String, ForeignKey("organizations.id"), nullable=False, index=True)

    serial_number = Column(String, nullable=False, index=True)
    manufacturer = Column(String, nullable=False)
    model = Column(String, nullable=False)
    chemistry = Column(Enum(Chemistry), nullable=False)
    nominal_capacity_kwh = Column(Float, nullable=False)   # original reference capacity
    nominal_capacity_ah = Column(Float)
    nominal_voltage = Column(Float, nullable=False)
    cell_count = Column(Integer)
    pack_configuration = Column(String)                     # e.g. "16S4P"
    manufacturing_date = Column(DateTime)
    installation_date = Column(DateTime)
    vehicle_association = Column(String)                    # vehicle / equipment id
    operating_environment = Column(String)                  # e.g. "tropical urban"
    current_owner = Column(String)
    fleet_group = Column(String, index=True)
    location = Column(String)
    is_demo = Column(Boolean, default=False)                # demo/simulated battery flag
    created_at = Column(DateTime, default=utcnow)

    organization = relationship("Organization", back_populates="batteries")
    measurements = relationship("Measurement", back_populates="battery",
                                cascade="all, delete-orphan")
    charging_sessions = relationship("ChargingSession", back_populates="battery",
                                     cascade="all, delete-orphan")
    health_assessments = relationship("HealthAssessment", back_populates="battery",
                                      cascade="all, delete-orphan")
    risk_assessments = relationship("RiskAssessment", back_populates="battery",
                                    cascade="all, delete-orphan")
    ownership_history = relationship("OwnershipRecord", back_populates="battery",
                                     cascade="all, delete-orphan")
    warranty = relationship("WarrantyRecord", back_populates="battery", uselist=False,
                            cascade="all, delete-orphan")


class OwnershipRecord(Base):
    __tablename__ = "battery_ownership_history"
    id = Column(String, primary_key=True, default=uid)
    battery_id = Column(String, ForeignKey("batteries.id"), nullable=False, index=True)
    owner_name = Column(String, nullable=False)
    transfer_date = Column(DateTime, default=utcnow)
    notes = Column(Text)

    battery = relationship("Battery", back_populates="ownership_history")


# ---------------------------------------------------------------- raw data (preserved)

class Measurement(Base):
    """Original timestamped measurement — never overwritten by derived values."""
    __tablename__ = "battery_measurements"
    id = Column(String, primary_key=True, default=uid)
    battery_id = Column(String, ForeignKey("batteries.id"), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    source = Column(Enum(ValueSource), nullable=False, default=ValueSource.bms_reported)

    pack_voltage = Column(Float)
    pack_current = Column(Float)
    soc_percent = Column(Float)
    temperature_c = Column(Float)
    max_cell_temp_c = Column(Float)
    min_cell_voltage = Column(Float)
    max_cell_voltage = Column(Float)
    internal_resistance_mohm = Column(Float)
    bms_reported_soh = Column(Float)
    cycle_count = Column(Float)
    fault_codes = Column(JSON, default=list)

    battery = relationship("Battery", back_populates="measurements")


class ChargingSession(Base):
    __tablename__ = "charging_sessions"
    id = Column(String, primary_key=True, default=uid)
    battery_id = Column(String, ForeignKey("batteries.id"), nullable=False, index=True)
    start_time = Column(DateTime, nullable=False, index=True)
    end_time = Column(DateTime, nullable=False)
    start_soc = Column(Float, nullable=False)
    end_soc = Column(Float, nullable=False)
    energy_kwh = Column(Float, nullable=False)
    avg_power_kw = Column(Float)
    avg_temperature_c = Column(Float)
    charging_type = Column(String, default="AC")  # AC / DC
    is_fast_charge = Column(Boolean, default=False)
    source = Column(Enum(ValueSource), default=ValueSource.bms_reported)

    battery = relationship("Battery", back_populates="charging_sessions")


class DischargingSession(Base):
    __tablename__ = "discharging_sessions"
    id = Column(String, primary_key=True, default=uid)
    battery_id = Column(String, ForeignKey("batteries.id"), nullable=False, index=True)
    start_time = Column(DateTime, nullable=False, index=True)
    end_time = Column(DateTime, nullable=False)
    energy_kwh = Column(Float, nullable=False)
    depth_of_discharge = Column(Float)
    avg_temperature_c = Column(Float)
    load_profile = Column(String)
    source = Column(Enum(ValueSource), default=ValueSource.bms_reported)


# ---------------------------------------------------------------- derived intelligence

class HealthAssessment(Base):
    __tablename__ = "health_assessments"
    id = Column(String, primary_key=True, default=uid)
    battery_id = Column(String, ForeignKey("batteries.id"), nullable=False, index=True)
    assessed_at = Column(DateTime, default=utcnow, index=True)
    soh_percent = Column(Float, nullable=False)
    estimated_capacity_kwh = Column(Float)
    capacity_fade_percent = Column(Float)
    equivalent_full_cycles = Column(Float)
    degradation_rate_pct_per_month = Column(Float)
    confidence = Column(Float, nullable=False)              # 0..1 data confidence
    methodology = Column(String, nullable=False)
    model_version = Column(String, nullable=False)
    source = Column(Enum(ValueSource), default=ValueSource.model_estimated)
    detail = Column(JSON, default=dict)

    battery = relationship("Battery", back_populates="health_assessments")


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    id = Column(String, primary_key=True, default=uid)
    battery_id = Column(String, ForeignKey("batteries.id"), nullable=False, index=True)
    detected_at = Column(DateTime, default=utcnow, index=True)
    category = Column(Enum(RiskCategory), nullable=False)
    severity = Column(Enum(RiskSeverity), nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text)
    supporting_evidence = Column(JSON, default=dict)
    methodology = Column(String)
    model_confidence = Column(Float)
    recommended_action = Column(Text)
    is_screening_indicator = Column(Boolean, default=True)  # NOT a confirmed safety condition

    battery = relationship("Battery", back_populates="risk_assessments")


class RULPrediction(Base):
    __tablename__ = "rul_predictions"
    id = Column(String, primary_key=True, default=uid)
    battery_id = Column(String, ForeignKey("batteries.id"), nullable=False, index=True)
    assessed_at = Column(DateTime, default=utcnow)
    scenario = Column(String, default="normal")
    estimated_months_remaining = Column(Float)
    lower_bound_months = Column(Float)
    upper_bound_months = Column(Float)
    confidence = Column(Float)
    eol_threshold_soh = Column(Float, default=70.0)
    key_factors = Column(JSON, default=list)
    model_version = Column(String)
    insufficient_data = Column(Boolean, default=False)


class SecondLifeAssessment(Base):
    __tablename__ = "second_life_assessments"
    id = Column(String, primary_key=True, default=uid)
    battery_id = Column(String, ForeignKey("batteries.id"), nullable=False, index=True)
    assessed_at = Column(DateTime, default=utcnow)
    recommended_application = Column(Enum(SecondLifeApplication))
    suitability = Column(String)      # suitable / conditional / unsuitable / needs_inspection
    estimated_usable_capacity_kwh = Column(Float)
    limitations = Column(JSON, default=list)
    required_inspection = Column(JSON, default=list)
    detail = Column(JSON, default=dict)
    requires_engineering_validation = Column(Boolean, default=True)  # always true


class ValuationAssessment(Base):
    __tablename__ = "valuation_assessments"
    id = Column(String, primary_key=True, default=uid)
    battery_id = Column(String, ForeignKey("batteries.id"), nullable=False, index=True)
    assessed_at = Column(DateTime, default=utcnow)
    value_low = Column(Float)
    value_high = Column(Float)
    currency = Column(String, default="USD")
    condition_grade = Column(String)
    confidence = Column(Float)
    factors = Column(JSON, default=dict)
    disclaimer = Column(String,
                        default="Estimated range, not a guaranteed selling price.")


class WarrantyRecord(Base):
    __tablename__ = "warranty_records"
    id = Column(String, primary_key=True, default=uid)
    battery_id = Column(String, ForeignKey("batteries.id"), nullable=False, unique=True)
    warranty_start = Column(DateTime)
    warranty_end = Column(DateTime)
    coverage = Column(Text)
    capacity_retention_threshold = Column(Float, default=70.0)
    manufacturer_terms = Column(JSON, default=dict)

    battery = relationship("Battery", back_populates="warranty")
    claims = relationship("WarrantyClaim", back_populates="warranty",
                          cascade="all, delete-orphan")


class WarrantyClaim(Base):
    __tablename__ = "warranty_claims"
    id = Column(String, primary_key=True, default=uid)
    warranty_id = Column(String, ForeignKey("warranty_records.id"), nullable=False, index=True)
    filed_at = Column(DateTime, default=utcnow)
    description = Column(Text)
    status = Column(String, default="submitted")  # submitted/under_review/approved/rejected
    platform_assessment = Column(JSON, default=dict)  # preliminary only — manufacturer decides
    manufacturer_decision = Column(String)

    warranty = relationship("WarrantyRecord", back_populates="claims")


class PassportEvent(Base):
    """Append-only passport event log with hash chaining (tamper-evident)."""
    __tablename__ = "passport_events"
    id = Column(String, primary_key=True, default=uid)
    battery_id = Column(String, ForeignKey("batteries.id"), nullable=False, index=True)
    created_at = Column(DateTime, default=utcnow, index=True)
    event_type = Column(String, nullable=False)
    payload = Column(JSON, default=dict)
    prev_hash = Column(String)
    record_hash = Column(String, nullable=False)


class Alert(Base):
    __tablename__ = "alerts"
    id = Column(String, primary_key=True, default=uid)
    organization_id = Column(String, index=True)
    battery_id = Column(String, index=True)
    severity = Column(String, default="info")
    title = Column(String, nullable=False)
    message = Column(Text)
    created_at = Column(DateTime, default=utcnow, index=True)
    acknowledged = Column(Boolean, default=False)

