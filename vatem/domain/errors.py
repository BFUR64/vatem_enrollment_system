class DomainError(ValueError):
    """Base error for invalid domain values or actions."""


class ValidationError(DomainError):
    """Raised when a domain input cannot be normalized or validated."""


class EnrollmentError(DomainError):
    """Raised for an enrollment action that cannot be completed."""
