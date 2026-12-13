import platform
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import (
    BaseSettings,
    EnvSettingsSource,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)

OperatingSystem = Literal["linux", "windows", "macos"]


def host_operating_system() -> OperatingSystem:
    system = platform.system()
    if system == "Darwin":
        return "macos"
    if system == "Windows":
        return "windows"
    if system == "Linux":
        return "linux"
    raise ValueError(f"Unsupported operating system: {system}")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    operating_system: OperatingSystem = Field(
        default_factory=host_operating_system, validation_alias="OS"
    )
    llm_provider: str = Field(default="openrouter")

    openrouter_api_key: str = Field(default="")
    openrouter_model: str = Field(default="openai/gpt-4o-mini")
    openrouter_site_url: str = Field(default="http://localhost")
    openrouter_app_name: str = Field(default="sys-stability-agent")

    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-2.5-flash")

    cpu_anomaly_threshold: float = Field(default=75.0)
    log_level: str = Field(default="INFO")
    audit_log_path: str = Field(default="logs/interventions.jsonl")

    @field_validator("operating_system", mode="before")
    @classmethod
    def normalize_operating_system(cls, value: str) -> str:
        name = value.strip().lower()
        if name in ("", "auto"):
            return host_operating_system()
        return {"windows_nt": "windows", "darwin": "macos"}.get(name, name)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Windows exports OS=Windows_NT automatically. Let .env choose the target
        # without changing environment precedence for API keys or other settings.
        if isinstance(env_settings, EnvSettingsSource):
            values = env_settings.env_vars
            if values.get("os") == "Windows_NT":
                env_settings.env_vars = {key: val for key, val in values.items() if key != "os"}
        return init_settings, env_settings, dotenv_settings, file_secret_settings


settings = Settings()
