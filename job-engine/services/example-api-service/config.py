from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    SERVICE_NAME: str = "example-api-service"
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    AMQP_URL: str
    REDIS_URL: str
    POSTGRES_DSN: str
    EXCHANGE_NAME: str = "job_engine"
    PORT: int = 8001

    class Config:
        env_file = ".env"


settings = Settings()
