from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    SERVICE_NAME: str = "example-job"
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    POSTGRES_DSN: str
    REDIS_URL: str

    class Config:
        env_file = ".env"


settings = Settings()
