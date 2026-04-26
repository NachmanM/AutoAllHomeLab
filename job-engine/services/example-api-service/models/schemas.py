from pydantic import BaseModel


class ExampleTaskPayload(BaseModel):
    input_text: str
    options: dict = {}
