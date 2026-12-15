from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    app_name: str = "IncidentAI"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = Field(8000, ge=1, le=65535)
    dashboard_port: int = Field(8501, ge=1, le=65535)
    database_url: str = "sqlite:///./incidentai.db"
    ai_provider: Literal["mock", "codex"] = "mock"
    app_api_key: SecretStr = Field(min_length=24)
    github_repo: str = Field("", pattern=r"^(?:[\w-]+/[\w.-]+)?$")
    github_token: SecretStr = SecretStr("")
    github_webhook_secret: SecretStr = SecretStr("")
    openai_api_key: SecretStr = SecretStr("")
    codex_executable: str = "codex"
    local_model_enabled: bool = False
    local_model_name: str = "qwen2.5-coder:7b"
    ollama_base_url: str = Field(
        "http://localhost:11434", pattern=r"^http://(localhost|127\.0\.0\.1):[0-9]{1,5}$"
    )
    dry_run: bool = True
    require_human_approval: bool = True
    max_repair_attempts: int = Field(3, ge=1, le=5)
    execution_timeout_seconds: int = Field(120, ge=5, le=600)
    max_patch_lines: int = Field(300, ge=1, le=500)
    max_request_bytes: int = Field(65536, ge=1024, le=1000000)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @model_validator(mode="after")
    def check(self):
        if self.github_repo.split("/")[-1] in {".", ".."}:
            raise ValueError("Invalid repository")
        if not self.require_human_approval:
            raise ValueError("Approval required")
        if not self.dry_run and not (self.github_repo and self.github_token.get_secret_value()):
            raise ValueError("Live mode requires GitHub configuration")
        return self


cfg = Settings()
