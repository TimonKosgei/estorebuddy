from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    public_base_url: str
    instagram_app_id: str
    instagram_app_secret: str
    token_encryption_key: str
    state_secret: str
    session_secret: str | None = None  # falls back to state_secret if not set
    meta_app_secret: str | None = None
    webhook_verify_token: str | None = None
    gemini_api_key: str | None = None


settings = Settings()
