from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr


class Settings(BaseSettings):
    app_name: str = "Twiggy"
    database_url: str
    jwt_secret: SecretStr
    access_token_minutes: int = 120
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    order_simulation_seconds_per_minute: float = 3
    order_simulation_min_duration_seconds: float = 60
    order_simulation_poll_seconds: float = 2

    groq_api_key: SecretStr
    groq_model: str = "openai/gpt-oss-120b"
    # Comma-separated tool-capable models. Disabled by default for reproducible evals.
    groq_fallback_models: str = ""

    mcp_url: str = "http://127.0.0.1:8000/mcp"


settings = Settings()
