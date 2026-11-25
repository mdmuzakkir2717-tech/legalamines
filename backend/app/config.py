from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = (
        "postgresql+psycopg://legalamine:legalamine_dev_password@localhost:5432/legalamine_db"

    )
    redis_url: str = "redis://localhost:6379/0"
    upload_dir: str = "./data/uploaads"
    max_uplpoad_bytes: int = 25*1024*1024

settings = Settings()