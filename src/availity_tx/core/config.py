import getpass

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration comes from environment variables or a local .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    availity_client_id: SecretStr
    availity_client_secret: SecretStr
    encryption_key: SecretStr
    run_by: str = Field(default_factory=getpass.getuser)

    availity_base_url: str = "https://api.availity.com"
    availity_scope: str = "hipaa"
    token_path: str = "/availity/v1/token"
    eligibility_path: str = "/availity/v1/coverages"
    claim_status_path: str = "/availity/v1/claim-statuses"
    eligibility_scenario_id: str | None = None
    claim_status_scenario_id: str | None = None
    # Sandbox-only feature; disable scenario overrides in production.
    allow_scenario_override: bool = True
    poll_attempts: int = Field(default=5, ge=1)
    poll_delay_seconds: float = Field(default=2.0, ge=0)

    db_path: str = "transactions.db"
    request_timeout_seconds: float = 30.0
    log_level: str = "INFO"
