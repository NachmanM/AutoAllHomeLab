from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    SERVICE_NAME: str = "example-worker"
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    AMQP_URL: str
    REDIS_URL: str
    POSTGRES_DSN: str
    QUEUE_NAME: str = "example_tasks"
    EXCHANGE_NAME: str = "job_engine"
    PREFETCH_COUNT: int = 1
    HEARTBEAT_INTERVAL_SECONDS: int = 30

    class Config:
        env_file = ".env"


settings = Settings()
