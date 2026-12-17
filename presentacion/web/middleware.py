"""Middleware de correlación de peticiones entre niveles físicos."""

import contextvars
import logging
import uuid

_request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar('request_id', default='-')


def get_current_request_id() -> str:
    """Devuelve el identificador de correlación de la petición actual."""
    return _request_id_var.get()


class RequestIdLogFilter(logging.Filter):
    """Inyecta el atributo request_id en cada registro de log."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_current_request_id()
        return True


class RequestIdMiddleware:
    """Lee o genera X-Request-ID y lo propaga en la respuesta."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = request.META.get('HTTP_X_REQUEST_ID', '').strip() or str(uuid.uuid4())
        request.request_id = request_id
        token = _request_id_var.set(request_id)
        try:
            response = self.get_response(request)
        finally:
            _request_id_var.reset(token)
        response['X-Request-ID'] = request_id
        return response
