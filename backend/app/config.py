from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"

    database_url: str = (
        "postgresql+psycopg://legalamine:legalamine_dev_password@localhost:5432/legalamine_db"

    )
    redis_url: str = "redis://localhost:6379/0"
    upload_dir: str = "./data/uploaads"
    max_uplpoad_bytes: int = 25*1024*1024

settings = Settings()