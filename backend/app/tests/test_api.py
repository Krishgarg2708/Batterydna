"""API integration tests over a fresh SQLite database."""
import os
import tempfile

os.environ["BATTERYDNA_DATABASE_URL"] = (
    "sqlite:///" + tempfile.mktemp(suffix=".db"))
os.environ["BATTERYDNA_SEED_DEMO_DATA"] = "false"

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


@pytest.fixture(scope="module")
def token():
    with client:
        r = client.post("/api/auth/register-organization", json={
            "organization_name": "TestCo", "email": "t@test.io",
            "full_name": "Tester", "password": "password123"})
        assert r.status_code == 200, r.text
        yield r.json()["access_token"]


def hdr(tok):
    return {"Authorization": f"Bearer {tok}"}


def test_full_flow(token):
    with client:
        # register battery
        r = client.post("/api/batteries", headers=hdr(token), json={
            "serial_number": "T-001", "manufacturer": "TestMfg", "model": "TM-1",
            "chemistry": "NMC", "nominal_capacity_kwh": 50, "nominal_voltage": 400,
            "current_owner": "TestCo"})
        assert r.status_code == 201, r.text
        bid = r.json()["id"]

        # ingest measurements
        from datetime import datetime, timedelta, timezone
        now = datetime.now(timezone.utc)
        ms = [{"timestamp": (now - timedelta(days=d)).isoformat(),
               "soc_percent": 60, "temperature_c": 25,
               "bms_reported_soh": 93 - d * 0.005, "source": "bms_reported"}
              for d in range(180, 0, -6)]
        r = client.post(f"/api/batteries/{bid}/measurements", headers=hdr(token), json=ms)
        assert r.status_code == 201 and r.json()["accepted"] == len(ms)

        # bad measurement rejected
        r = client.post(f"/api/batteries/{bid}/measurements", headers=hdr(token),
                        json=[{"timestamp": now.isoformat(), "soc_percent": 150}])
        assert r.status_code == 422  # pydantic range validation

        # charging session + assessment
        r = client.post(f"/api/batteries/{bid}/charging-sessions", headers=hdr(token),
                        json={"start_time": (now - timedelta(days=2)).isoformat(),
                              "end_time": (now - timedelta(days=2, hours=-2)).isoformat(),
                              "start_soc": 20, "end_soc": 80, "energy_kwh": 28})
        assert r.status_code == 201
        r = client.post(f"/api/batteries/{bid}/assess", headers=hdr(token))
        assert r.status_code == 200
        body = r.json()
        assert body["soh"]["soh_percent"] is not None
        assert body["value_provenance"] == "model_estimated"
        assert body["intelligence_score"]["score"] > 0

        # passport chain verifies, public view hides owner
        r = client.get(f"/api/batteries/{bid}/passport/verify", headers=hdr(token))
        assert r.json()["valid"] is True
        r = client.get(f"/api/public/passport/{bid}")
        assert r.status_code == 200
        assert "current_owner" not in r.json()
        assert r.json()["privacy_note"]

        # fleet dashboard
        r = client.get("/api/fleet/dashboard", headers=hdr(token))
        assert r.json()["kpis"]["total_batteries"] == 1

        # unauthenticated access denied
        assert client.get("/api/fleet/dashboard").status_code == 401


def test_org_isolation(token):
    with client:
        r2 = client.post("/api/auth/register-organization", json={
            "organization_name": "OtherCo", "email": "o@test.io",
            "full_name": "Other", "password": "password123"})
        tok2 = r2.json()["access_token"]
        mine = client.get("/api/batteries", headers=hdr(token)).json()
        theirs = client.get("/api/batteries", headers=hdr(tok2)).json()
        assert len(mine) >= 1 and theirs == []
        # cross-org access to a battery is a 404
        r = client.get(f"/api/batteries/{mine[0]['id']}", headers=hdr(tok2))
        assert r.status_code == 404
