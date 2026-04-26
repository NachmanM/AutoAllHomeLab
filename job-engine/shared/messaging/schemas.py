from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field
import uuid


class TaskMessage(BaseModel):
    task_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    task_type: str
    correlation_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    priority: Literal["low", "normal", "high"] = "normal"
    retry_count: int = 0
    max_retries: int = 3
    created_at: datetime = Field(default_factory=datetime.utcnow)
    payload: dict
    reply_to: str | None = None
    source_service: str
