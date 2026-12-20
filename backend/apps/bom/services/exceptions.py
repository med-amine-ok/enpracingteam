"""Domain exceptions for apps.bom, mapped cleanly to HTTP 400/403/404 in DRF views."""


class BomValidationError(ValueError):
    """Raised when a BOM business rule or state invariant is violated (HTTP 400)."""


class BomPermissionError(PermissionError):
    """Raised when an actor lacks scoped authority for a BOM action (HTTP 403)."""
