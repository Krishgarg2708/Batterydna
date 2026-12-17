"""Pydantic schemas for the BatteryDNA API."""
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import (
    Chemistry,
    RiskCategory,
    RiskSeverity,
    Role,
    SecondLifeApplication,
    ValueSource,
)


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ------------- auth
class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: Role
    full_name: str
    organization_id: str


class RegisterOrgRequest(BaseModel):
    organization_name: str
    org_type: str = "fleet_operator"
    email: EmailStr
    full_name: str
    password: str = Field(min_length=8)


class UserOut(ORMModel):
    id: str
    email: str
    full_name: str
    role: Role
    organization_id: str


# ------------- battery
class BatteryCreate(BaseModel):
    serial_number: str
    manufacturer: str
    model: str
    chemistry: Chemistry
    nominal_capacity_kwh: float = Field(gt=0)
    nominal_voltage: float = Field(gt=0)
    nominal_capacity_ah: Optional[float] = None
    cell_count: Optional[int] = None
    pack_configuration: Optional[str] = None
    manufacturing_date: Optional[datetime] = None
    installation_date: Optional[datetime] = None
    vehicle_association: Optional[str] = None
    operating_environment: Optional[str] = None
    current_owner: Optional[str] = None
    fleet_group: Optional[str] = None
    location: Optional[str] = None


class BatteryOut(ORMModel):
    id: str
    serial_number: str
    manufacturer: str
    model: str
    chemistry: Chemistry
    nominal_capacity_kwh: float
    nominal_voltage: float
    cell_count: Optional[int] = None
    pack_configuration: Optional[str] = None
    manufacturing_date: Optional[datetime] = None
    installation_date: Optional[datetime] = None
    vehicle_association: Optional[str] = None
    current_owner: Optional[str] = None
    fleet_group: Optional[str] = None
    location: Optional[str] = None
    is_demo: bool
    created_at: datetime


# ------------- data ingestion
class MeasurementIn(BaseModel):
    timestamp: datetime
    source: ValueSource = ValueSource.bms_reported
    pack_voltage: Optional[float] = None
    pack_current: Optional[float] = None
    soc_percent: Optional[float] = Field(default=None, ge=0, le=100)
    temperature_c: Optional[float] = None
    max_cell_temp_c: Optional[float] = None
    min_cell_voltage: Optional[float] = None
    max_cell_voltage: Optional[float] = None
    internal_resistance_mohm: Optional[float] = None
    bms_reported_soh: Optional[float] = Field(default=None, ge=0, le=110)
    cycle_count: Optional[float] = None
    fault_codes: list[str] = []


class ChargingSessionIn(BaseModel):
    start_time: datetime
    end_time: datetime
    start_soc: float = Field(ge=0, le=100)
    end_soc: float = Field(ge=0, le=100)
    energy_kwh: float = Field(ge=0)
    avg_power_kw: Optional[float] = None
    avg_temperature_c: Optional[float] = None
    charging_type: str = "AC"
    is_fast_charge: bool = False
    source: ValueSource = ValueSource.bms_reported


class ChargingSessionOut(ORMModel):
    id: str
    start_time: datetime
    end_time: datetime
    start_soc: float
    end_soc: float
    energy_kwh: float
    avg_power_kw: Optional[float] = None
    avg_temperature_c: Optional[float] = None
    charging_type: str
    is_fast_charge: bool
    source: ValueSource


# ------------- intelligence outputs
class HealthAssessmentOut(ORMModel):
    id: str
    assessed_at: datetime
    soh_percent: float
    estimated_capacity_kwh: Optional[float] = None
    capacity_fade_percent: Optional[float] = None
    equivalent_full_cycles: Optional[float] = None
    degradation_rate_pct_per_month: Optional[float] = None
    confidence: float
    methodology: str
    model_version: str
    source: ValueSource
    detail: dict[str, Any] = {}


class RiskAssessmentOut(ORMModel):
    id: str
    detected_at: datetime
    category: RiskCategory
    severity: RiskSeverity
    title: str
    description: Optional[str] = None
    supporting_evidence: dict[str, Any] = {}
    methodology: Optional[str] = None
    model_confidence: Optional[float] = None
    recommended_action: Optional[str] = None
    is_screening_indicator: bool


class RULOut(ORMModel):
    id: str
    assessed_at: datetime
    scenario: str
    estimated_months_remaining: Optional[float] = None
    lower_bound_months: Optional[float] = None
    upper_bound_months: Optional[float] = None
    confidence: Optional[float] = None
    eol_threshold_soh: float
    key_factors: list[Any] = []
    model_version: Optional[str] = None
    insufficient_data: bool


class SecondLifeOut(ORMModel):
    id: str
    assessed_at: datetime
    recommended_application: Optional[SecondLifeApplication] = None
    suitability: Optional[str] = None
    estimated_usable_capacity_kwh: Optional[float] = None
    limitations: list[Any] = []
    required_inspection: list[Any] = []
    detail: dict[str, Any] = {}
    requires_engineering_validation: bool


class ValuationOut(ORMModel):
    id: str
    assessed_at: datetime
    value_low: Optional[float] = None
    value_high: Optional[float] = None
    currency: str
    condition_grade: Optional[str] = None
    confidence: Optional[float] = None
    factors: dict[str, Any] = {}
    disclaimer: str


class WarrantyOut(BaseModel):
    warranty_start: Optional[datetime] = None
    warranty_end: Optional[datetime] = None
    coverage: Optional[str] = None
    capacity_retention_threshold: float
    eligibility_status: str
    current_estimated_soh: Optional[float] = None
    missing_information: list[str] = []
    note: str = ("Preliminary platform assessment only — the manufacturer makes "
                 "the final warranty decision.")
