from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    SERVICE_NAME: str = "api-gateway"
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    REDIS_URL: str
    POSTGRES_DSN: str
    PORT: int = 8000

    class Config:
        env_file = ".env"


settings = Settings()
