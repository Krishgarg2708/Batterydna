"""BatteryDNA — Battery Intelligence & Lifecycle Management Platform."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import assessments, auth, batteries, fleet, passport, reports
from app.config import settings
from app.database import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    if settings.seed_demo_data:
        from app.services.seed import seed_demo
        seed_demo()
    yield


app = FastAPI(
    title="BatteryDNA API",
    description="Every Battery Has a Story. Know Its Future. — Battery health, "
                "lifecycle intelligence, and risk assessment platform.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (auth.router, batteries.router, assessments.router,
          passport.router, fleet.router, reports.router):
    app.include_router(r)


@app.get("/api/health")
def healthcheck():
    return {"status": "ok", "service": settings.app_name,
            "tagline": settings.app_tagline}
