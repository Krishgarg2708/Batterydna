# BatteryDNA

**Every Battery Has a Story. Know Its Future.**

AI-powered battery health, lifecycle intelligence, and risk assessment platform.
Every registered battery gets a unique BatteryDNA identity, a continuously
updated health record, and a tamper-evident digital passport.

## What's implemented

| Module | Where |
|---|---|
| Digital battery identity & registration | `backend/app/api/batteries.py`, `models/entities.py` |
| SOH estimation (BMS + chemistry-fade fusion) | `backend/app/battery_engine/soh_estimation.py` |
| Degradation intelligence (fade rate, resistance, EFC) | same engine + measurement APIs |
| Charging & usage analytics with behavior insights | `battery_engine/charging_analytics.py` |
| Risk assessment (thermal/electrical/degradation/operational screening) | `battery_engine/risk_assessment.py` |
| Remaining Useful Life with scenario analysis | `battery_engine/rul_prediction.py` |
| Second-life suitability (threshold-gated, never SOH-alone) | `battery_engine/second_life.py` |
| Resale valuation (explainable, range + disclaimer) | `battery_engine/valuation.py` |
| Warranty intelligence (preliminary assessment only) | `battery_engine/warranty.py` |
| Data Confidence Engine | `battery_engine/confidence.py` |
| BatteryDNA Intelligence Score (explainable 0–100) | `battery_engine/intelligence_score.py` |
| Digital passport — hash-chained, public verification with privacy controls | `services/passport.py`, `api/passport.py` |
| Fleet dashboard with KPIs and filters | `api/fleet.py` |
| Reports (JSON full report, CSV export) | `api/reports.py` |
| BMS integration layer + simulator adapter | `integrations/bms/` |
| Auth (JWT), RBAC roles, org isolation, audit logging | `authentication/`, `models` |
| Demo environment — 4 simulated batteries | `services/seed.py` |
| React frontend (dashboard, registry, battery detail with 5 analysis tabs, registration, login) | `frontend/src` |

## Quick start (Docker)

```bash
cp .env.example .env   # edit secrets
docker compose up --build
# Frontend: http://localhost:8080   API docs: http://localhost:8000/docs
```

## Quick start (local dev)

```bash
# Backend (SQLite by default, seeds demo data)
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev            # http://localhost:5173 (proxies /api to :8000)
```

**Demo login:** `demo@batterydna.io` / `demo12345` — four fictional batteries
(e-scooter LFP, EV NMC, industrial storage, aged used-EV pack with a simulated
thermal event). All demo values are labelled `simulated`.

## Tests

```bash
cd backend && python -m pytest app/tests
```

15 tests cover the engines (no-data refusal, degradation-trend detection,
risk thresholds, RUL scenario ordering, second-life gating, valuation
disclaimers, data confidence, BMS simulator validation) and the API
(registration → ingestion → assessment → passport → fleet, org isolation,
auth rejection).

## Data integrity principles

- **Provenance on every value**: `measured`, `bms_reported`, `model_estimated`,
  `manufacturer_reported`, `simulated` — original measurements are stored
  immutably, separate from derived assessments.
- **No fabricated metrics**: with no data, SOH/RUL return
  `insufficient_data` instead of a number.
- **Screening ≠ safety**: risk findings are screening indicators; a low risk
  score is never presented as a safety guarantee.
- **Second-life gating**: recommendations require configurable per-application
  thresholds *and* no blocking risk findings, and always demand physical
  inspection + engineering validation.
- **Tamper-evident passports**: SHA-256 hash chaining over the event log;
  public verification pages withhold owner identity.
- **Preliminary warranty assessments**: manufacturer makes the final decision.

## Architecture

```
backend/app/
  main.py               FastAPI app, CORS, router mounting
  config/ database/     Settings (env-driven), SQLAlchemy session
  models/entities.py    30+ entities: orgs, users, batteries, measurements,
                        sessions, assessments, warranty, passport events, audit
  authentication/       PBKDF2 password hashing, JWT, role checks
  battery_engine/       Independently testable intelligence engines
  integrations/bms/     Adapter interface + simulator (CAN/MQTT/Modbus adapters
                        implement the same BMSAdapter contract)
  services/             Assessment orchestration, passport chain, demo seeder
  api/                  auth, batteries, assessments, passport, fleet, reports
  tests/                engine unit tests + API integration tests
frontend/src/
  pages/                Login, Dashboard, Registry, RegisterBattery,
                        BatteryDetail (Health / Charging / Risk /
                        Lifecycle / Passport tabs)
  components/           Layout, UI primitives, battery visualization
```

PostgreSQL (TimescaleDB-compatible schema) + Redis in `docker-compose.yml`;
SQLite fallback for zero-dependency local dev.

## Roadmap (phases 5–6 of the build plan)

MFA, per-endpoint rate limiting, PDF report rendering, MQTT/CAN hardware
adapters beyond the simulator, battery-to-battery cohort comparison UI,
developer portal, model registry with validation datasets per chemistry.
