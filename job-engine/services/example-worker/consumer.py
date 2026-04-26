from handlers.example_handler import handle_example_task
from shared.exceptions import ValidationError
from shared.messaging import BaseConsumer, TaskMessage


class ExampleConsumer(BaseConsumer):
    TASK_HANDLERS = {
        "example_task": handle_example_task,
        # new task types: add one line here
    }

    async def handle(self, message: TaskMessage) -> dict:
        handler = self.TASK_HANDLERS.get(message.task_type)
        if not handler:
            raise ValidationError(
                f"Unknown task_type: {message.task_type}",
                details={"known_types": list(self.TASK_HANDLERS.keys())},
            )
        return await handler(message.payload, self._logger)
