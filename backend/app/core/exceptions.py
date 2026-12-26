class DomainError(Exception):
    def __init__(self, message: str, status_code: int = 400, code: str = "BAD_REQUEST", details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details or {}


class NotFoundError(DomainError):
    def __init__(self, message: str = "Resource not found", details: dict | None = None):
        super().__init__(message=message, status_code=404, code="NOT_FOUND", details=details)


class ConflictError(DomainError):
    def __init__(self, message: str = "Conflict detected", details: dict | None = None):
        super().__init__(message=message, status_code=409, code="CONFLICT", details=details)


class ForbiddenError(DomainError):
    def __init__(self, message: str = "Insufficient permissions", details: dict | None = None):
        super().__init__(message=message, status_code=403, code="FORBIDDEN", details=details)


class ValidationDomainError(DomainError):
    def __init__(self, message: str = "Validation failed", details: dict | None = None):
        super().__init__(message=message, status_code=422, code="VALIDATION_ERROR", details=details)
