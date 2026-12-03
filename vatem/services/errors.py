from __future__ import annotations

from collections.abc import Mapping


class ServiceError(Exception):
    """Base error for application use-case failures."""


class ValidationServiceError(ServiceError):
    def __init__(self, errors: Mapping[str, str]) -> None:
        super().__init__("input validation failed")
        self.errors = dict(errors)


class AuthorizationError(ServiceError):
    """Raised when an identity cannot perform a use case."""


class NotFoundError(ServiceError):
    """Raised when a required domain record does not exist."""


class ConflictError(ServiceError):
    """Raised when a requested state conflicts with existing data."""
