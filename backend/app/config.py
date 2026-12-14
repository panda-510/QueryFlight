from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

from app.plans.models import PlanLimits
from app.runtime_analysis.models import DetectionConfig


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore", env_nested_delimiter="__")

    postgres_host: str = "127.0.0.1"
    postgres_port: int = Field(default=5433, ge=1, le=65535)
    postgres_user: str = "queryflight"
    postgres_password: SecretStr
    postgres_db: str = "queryflight_demo"
    metadata_path: Path = Path("./data/metadata.db")
    static_dir: Path = Path("../frontend/dist")
    docs_dir: Path = Path("../frontend/node_modules/swagger-ui-dist")

    trace_capacity: int = Field(default=100, ge=1, le=1000)
    trace_page_limit: int = Field(default=25, ge=1, le=100)
    trace_query_limit: int = Field(default=100, ge=1, le=100)

    runtime_analysis: DetectionConfig = Field(default_factory=DetectionConfig)
    plan_db_user: str = "queryflight_plan"
    plan_db_password: SecretStr | None = None
    plan_limits: PlanLimits = Field(default_factory=PlanLimits)

    @property
    def plan_database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.plan_db_user,
            password=self.plan_db_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )
