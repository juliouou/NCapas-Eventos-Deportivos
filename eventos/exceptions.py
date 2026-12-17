from django.core.exceptions import ValidationError


class RecursoNoEncontradoError(ValidationError):
    """Excepción de negocio cuando el recurso solicitado no existe (HTTP 404)."""


class ConflictoNegocioError(ValidationError):
    """Excepción de negocio ante conflicto de estado o integridad operativa (HTTP 409)."""
