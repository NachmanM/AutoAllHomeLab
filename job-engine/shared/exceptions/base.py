class JobEngineError(Exception):
    http_status: int = 500
    error_code: str = "INTERNAL_ERROR"

    def __init__(self, message: str, details: dict | None = None, **kwargs):
        super().__init__(message)
        self.message = message
        self.details = details or {}
        for key, value in kwargs.items():
            setattr(self, key, value)


class NotFoundError(JobEngineError):
    http_status = 404
    error_code = "NOT_FOUND"


class ValidationError(JobEngineError):
    http_status = 422
    error_code = "VALIDATION_ERROR"


class ExternalServiceError(JobEngineError):
    http_status = 502
    error_code = "EXTERNAL_SERVICE_ERROR"

    def __init__(self, message: str, service_name: str, details: dict | None = None, **kwargs):
        super().__init__(message, details, **kwargs)
        self.service_name = service_name


class RateLimitedError(ExternalServiceError):
    error_code = "RATE_LIMITED"

    def __init__(self, message: str, service_name: str, retry_after_seconds: int, details: dict | None = None):
        super().__init__(message, service_name, details)
        self.retry_after_seconds = retry_after_seconds


class AuthenticationError(JobEngineError):
    http_status = 401
    error_code = "AUTH_ERROR"


class QueueError(JobEngineError):
    http_status = 500
    error_code = "QUEUE_ERROR"
