import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, PrivateAttr, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

from app.plans.models import PlanLimits
from app.runtime_analysis.models import DetectionConfig


class ExternalDatabaseProfile(BaseModel):
    _pin: str | None = PrivateAttr(default=None)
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


class SandboxSettings(BaseModel):
    """Credentials for the fixed, private Compose sandbox service."""

    host: Literal["sandbox-db"] = "sandbox-db"
    port: int = Field(default=5432, ge=1, le=65535)
    control_database: Literal["queryflight_sandbox_control"] = "queryflight_sandbox_control"
    admin_username: Literal["qf_sandbox_admin"] = "qf_sandbox_admin"
    admin_password: SecretStr | None = None
    instance_token: SecretStr | None = None
    dataset_mib: int = Field(default=2048, ge=32, le=4096)
    reserve_mib: int = Field(default=2048, ge=1024, le=8192)
    generation_seconds: int = Field(default=600, ge=1, le=900)
    max_tables: int = Field(default=20, ge=1, le=30)
    max_columns_per_table: int = Field(default=64, ge=1, le=128)
    max_constraints: int = Field(default=100, ge=1, le=200)
    max_indexes: int = Field(default=100, ge=1, le=200)
    max_schema_bytes: int = Field(default=131072, ge=4096, le=524288)
    connect_timeout: int = Field(default=3, ge=1, le=10)
    statement_ms: int = Field(default=5000, ge=100, le=10000)
    lock_ms: int = Field(default=1000, ge=50, le=3000)
    create_timeout_seconds: int = Field(default=60, ge=10, le=120)

    @field_validator("admin_password", "instance_token", mode="before")
    @classmethod
    def reject_blank_credentials(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @model_validator(mode="after")
    def require_complete_identity(self):
        credentials = (self.admin_password, self.instance_token)
        if any(value is not None for value in credentials) and not all(
            value is not None and value.get_secret_value() for value in credentials
        ):
            raise ValueError(
                "Sandbox service requires both a dedicated admin password and instance token."
            )
        return self

    @property
    def configured(self) -> bool:
        return self.admin_password is not None and self.instance_token is not None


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
    sandbox: SandboxSettings = Field(default_factory=SandboxSettings)

    @model_validator(mode="after")
    def isolate_sandbox_credentials(self):
        if not self.sandbox.configured:
            return self
        sandbox_password = self.sandbox.admin_password.get_secret_value()
        secrets = [self.postgres_password.get_secret_value()]
        if self.plan_db_password is not None:
            secrets.append(self.plan_db_password.get_secret_value())
        if self.external_database.password is not None:
            secrets.append(self.external_database.password.get_secret_value())
        identity_token = self.sandbox.instance_token.get_secret_value()
        if (
            sandbox_password in secrets
            or identity_token in secrets
            or identity_token == sandbox_password
        ):
            raise ValueError("Sandbox credentials must be distinct from source credentials.")
        if self.external_database.username == self.sandbox.admin_username:
            raise ValueError("Sandbox and source database roles must be distinct.")
        if self.external_database.host == self.sandbox.host and (
            self.external_database.port == self.sandbox.port
        ):
            raise ValueError("Sandbox and source databases must use separate service endpoints.")
        return self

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
