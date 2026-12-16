import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

from app.plans.models import PlanLimits
from app.runtime_analysis.models import DetectionConfig


class ExternalDatabaseProfile(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    environment: Literal["development", "test"] = "development"
    host: str | None = Field(default=None, max_length=253)
    port: int = Field(default=5432, ge=1, le=65535)
    database: str | None = Field(default=None, max_length=63)
    username: str | None = Field(default=None, max_length=63)
    password: SecretStr | None = None
    schemas: str = "public"
    allow_estimated_plans: bool = False
    sslmode: Literal["verify-full", "verify-ca", "require", "disable"] = "verify-full"
    sslrootcert: Path | None = None
    connect_timeout: int = Field(default=3, ge=1, le=10)
    statement_ms: int = Field(default=2000, ge=100, le=5000)
    lock_ms: int = Field(default=250, ge=50, le=1000)
    concurrency: int = Field(default=2, ge=1, le=4)

    @field_validator(
        "name", "host", "database", "username", "password", "sslrootcert", mode="before"
    )
    @classmethod
    def empty_is_unconfigured(cls, value):
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def require_complete_profile(self):
        required = (self.name, self.host, self.database, self.username, self.password)
        if any(value is not None for value in required) and not all(
            value is not None and (not isinstance(value, str) or value.strip())
            for value in required
        ):
            raise ValueError(
                "External PostgreSQL profile requires name, host, database, username and password."
            )
        if self.password is not None and not self.password.get_secret_value():
            raise ValueError("External PostgreSQL password must not be empty.")
        schemas = self.permitted_schemas
        if not schemas or len(schemas) > 8:
            raise ValueError("Configure between one and eight permitted PostgreSQL schemas.")
        if len(set(schemas)) != len(schemas) or any(
            len(schema) > 63 or not re.fullmatch(r"[a-z_][a-z0-9_]*", schema) for schema in schemas
        ):
            raise ValueError(
                "Permitted PostgreSQL schemas must be unique simple lowercase identifiers."
            )
        local_test_fixture = self.environment == "test" and self.host == "test-db"
        if self.sslmode == "disable" and not (self.host_is_local or local_test_fixture):
            raise ValueError("TLS cannot be disabled for this PostgreSQL host.")
        if not (self.host_is_local or local_test_fixture) and self.sslmode != "verify-full":
            raise ValueError(
                "Remote PostgreSQL profiles require TLS with full certificate verification."
            )
        return self

    @property
    def configured(self) -> bool:
        return self.host is not None

    @property
    def permitted_schemas(self) -> list[str]:
        return [part.strip() for part in self.schemas.split(",") if part.strip()]

    @property
    def host_is_local(self) -> bool:
        return self.host in {
            "localhost",
            "127.0.0.1",
            "::1",
        }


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
    external_database: ExternalDatabaseProfile = Field(default_factory=ExternalDatabaseProfile)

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
