"""BatteryDNA platform configuration."""
from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "BatteryDNA"
    app_tagline: str = "Every Battery Has a Story. Know Its Future."
    environment: str = "development"

    # Database: PostgreSQL in production, SQLite fallback for local dev/demo.
    database_url: str = "sqlite:///./batterydna.db"

    # Auth
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 8

    # Demo
    seed_demo_data: bool = True

    # CORS
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    class Config:
        env_file = ".env"
        env_prefix = "BATTERYDNA_"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
