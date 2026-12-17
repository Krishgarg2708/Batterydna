"""Simulated BMS adapter for development and demonstrations.

Produces physically plausible telemetry streams; all values are labelled
`simulated` downstream. A physical CAN/Modbus/MQTT adapter implements the
same BMSAdapter interface.
"""
import math
import random
from datetime import datetime, timedelta, timezone

from .base import BMSAdapter, NormalizedMeasurement


class SimulatedBMSAdapter(BMSAdapter):
    provider = "simulator"

    def __init__(self, nominal_voltage: float = 350.0, cell_count: int = 96,
                 soh: float = 95.0, seed: int | None = None):
        self.nominal_voltage = nominal_voltage
        self.cell_count = cell_count
        self.soh = soh
        self.rng = random.Random(seed)

    def authenticate(self, credentials: dict) -> bool:
        return True  # simulator accepts any credentials

    def poll(self, device_id: str, points: int = 24,
             start: datetime | None = None) -> list[NormalizedMeasurement]:
        start = start or datetime.now(timezone.utc) - timedelta(hours=points)
        out = []
        soc = self.rng.uniform(40, 90)
        for i in range(points):
            ts = start + timedelta(hours=i)
            soc = max(5, min(100, soc + self.rng.uniform(-8, 8)))
            cell_v = 3.2 + (soc / 100) * 0.9 + self.rng.uniform(-0.02, 0.02)
            temp = 25 + 8 * math.sin(i / 24 * 2 * math.pi) + self.rng.uniform(-2, 2)
            out.append(NormalizedMeasurement(
                timestamp=ts,
                pack_voltage=round(cell_v * self.cell_count, 1),
                pack_current=round(self.rng.uniform(-150, 150), 1),
                soc_percent=round(soc, 1),
                temperature_c=round(temp, 1),
                max_cell_temp_c=round(temp + self.rng.uniform(0, 3), 1),
                min_cell_voltage=round(cell_v - self.rng.uniform(0, 0.03), 3),
                max_cell_voltage=round(cell_v + self.rng.uniform(0, 0.03), 3),
                internal_resistance_mohm=round(50 * (100 / max(self.soh, 1)) ** 1.5
                                               + self.rng.uniform(-2, 2), 2),
                bms_reported_soh=round(self.soh + self.rng.uniform(-0.4, 0.4), 1),
            ))
        return out
