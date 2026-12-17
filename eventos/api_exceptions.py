from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler
from .exceptions import ConflictoNegocioError, RecursoNoEncontradoError


def format_error_payload(detail: str, errors: dict = None) -> dict:
    """Construye el formato uniforme de error definido en el contrato REST."""
    return {
        'detail': detail,
        'errors': errors if errors is not None else {},
    }


def validation_error_to_response(exc: DjangoValidationError) -> Response:
    """Mapea excepciones de negocio a códigos HTTP 404, 409 o 400."""
    if hasattr(exc, 'message_dict'):
        errors = exc.message_dict
        messages_list = [msg for msgs in errors.values() for msg in msgs]
        detail = messages_list[0] if messages_list else 'Error de validación.'
    else:
        messages_list = list(exc.messages)
        detail = messages_list[0] if messages_list else str(exc)
        errors = {'non_field_errors': messages_list} if messages_list else {}

    if isinstance(exc, RecursoNoEncontradoError):
        http_status = status.HTTP_404_NOT_FOUND
    elif isinstance(exc, ConflictoNegocioError):
        http_status = status.HTTP_409_CONFLICT
    else:
        http_status = status.HTTP_400_BAD_REQUEST

    return Response(format_error_payload(detail, errors), status=http_status)


def custom_exception_handler(exc, context):
    """Normaliza errores de DRF y excepciones de dominio al formato estándar."""
    if isinstance(exc, DjangoValidationError):
        return validation_error_to_response(exc)

    response = exception_handler(exc, context)
    if response is None:
        return None

    data = response.data
    if isinstance(data, dict) and 'detail' in data and len(data) == 1:
        response.data = format_error_payload(str(data['detail']), {})
    elif isinstance(data, dict):
        first_error = next(iter(data.values()), ['Error de validación en los datos enviados.'])
        detail = first_error[0] if isinstance(first_error, list) and first_error else str(first_error)
        response.data = format_error_payload(str(detail), data)
    elif isinstance(data, list):
        detail = str(data[0]) if data else 'Error de validación.'
        response.data = format_error_payload(detail, {'non_field_errors': data})

    return response
