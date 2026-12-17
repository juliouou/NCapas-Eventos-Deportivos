import contextvars
import logging
import uuid

logger = logging.getLogger(__name__)
_request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar('request_id', default='-')


def get_request_id() -> str:
    """Devuelve el X-Request-ID asociado a la petición actual."""
    return _request_id_ctx.get()


class RequestIDFilter(logging.Filter):
    """Inyecta request_id en los registros de logging."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id()
        return True


class RequestIDMiddleware:
    """Propaga y registra X-Request-ID entre niveles físicos (PC 1 -> PC 2)."""

    HEADER_NAME = 'HTTP_X_REQUEST_ID'
    RESPONSE_HEADER = 'X-Request-ID'

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming_id = request.META.get(self.HEADER_NAME, '').strip()
        request_id = incoming_id or str(uuid.uuid4())
        request.request_id = request_id
        token = _request_id_ctx.set(request_id)
        try:
            response = self.get_response(request)
            logger.info("%s %s -> %s", request.method, request.path, response.status_code)
        finally:
            _request_id_ctx.reset(token)
        response[self.RESPONSE_HEADER] = request_id
        return response
