"""BMS adapter interface.

BatteryDNA does not assume a universal BMS protocol: each provider
(CAN bus, CANopen, Modbus, MQTT, vendor REST API) gets its own adapter
that authenticates, validates units, and normalizes to this shape.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class NormalizedMeasurement:
    timestamp: datetime
    pack_voltage: float | None = None
    pack_current: float | None = None
    soc_percent: float | None = None
    temperature_c: float | None = None
    max_cell_temp_c: float | None = None
    min_cell_voltage: float | None = None
    max_cell_voltage: float | None = None
    internal_resistance_mohm: float | None = None
    bms_reported_soh: float | None = None
    cycle_count: float | None = None
    fault_codes: list[str] = field(default_factory=list)

    def validate(self) -> list[str]:
        problems = []
        if self.soc_percent is not None and not (0 <= self.soc_percent <= 100):
            problems.append(f"SOC out of range: {self.soc_percent}")
        if self.temperature_c is not None and not (-60 <= self.temperature_c <= 120):
            problems.append(f"Temperature implausible: {self.temperature_c}")
        if self.pack_voltage is not None and self.pack_voltage < 0:
            problems.append("Negative pack voltage")
        return problems


class BMSAdapter(ABC):
    provider: str = "generic"

    @abstractmethod
    def authenticate(self, credentials: dict) -> bool: ...

    @abstractmethod
    def poll(self, device_id: str) -> list[NormalizedMeasurement]: ...
