"""Cliente HTTP para comunicarse con el Nivel de Negocio (PC 2)."""

from datetime import datetime
import logging
from typing import Any, Optional

from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
import requests

from .middleware import get_current_request_id

logger = logging.getLogger(__name__)


class ApiError(Exception):
    """Error base devuelto al consumir la API de Negocio."""

    def __init__(self, status_code: int, detail: str, errors: Optional[dict] = None):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.errors = errors or {}


class ApiNotFoundError(ApiError):
    """Recurso no encontrado en el Nivel de Negocio (HTTP 404)."""


class ApiValidationError(ApiError):
    """Error de validación o regla de negocio en el Nivel de Negocio (HTTP 400/409)."""


class ApiUnavailableError(ApiError):
    """El Nivel de Negocio no responde o devolvió un error interno (HTTP 5xx/red)."""


def _parse_iso_datetime(value: Any) -> Any:
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str) and value.strip():
        dt = parse_datetime(value.strip())
        if dt is None:
            return value
    else:
        return value

    if settings.USE_TZ and timezone.is_naive(dt):
        return timezone.make_aware(dt, timezone.get_current_timezone())
    return dt


def _normalizar_fechas(item: dict, campos: tuple[str, ...]) -> dict:
    resultado = dict(item)
    for campo in campos:
        if campo in resultado and resultado[campo] is not None:
            resultado[campo] = _parse_iso_datetime(resultado[campo])
    return resultado


def _normalizar_deporte(data: dict) -> dict:
    deporte = _normalizar_fechas(data, ('fecha_creacion',))
    if isinstance(deporte.get('eventos'), list):
        deporte['eventos'] = [_normalizar_evento(ev) for ev in deporte['eventos']]
    return deporte


def _normalizar_participante(data: dict) -> dict:
    participante = _normalizar_fechas(data, ('fecha_creacion',))
    if not participante.get('nombre_completo'):
        nombre = participante.get('nombre', '')
        apellido = participante.get('apellido', '')
        participante['nombre_completo'] = f'{nombre} {apellido}'.strip()
    if isinstance(participante.get('eventos'), list):
        participante['eventos'] = [_normalizar_evento(ev) for ev in participante['eventos']]
    return participante


def _normalizar_inscripcion(data: dict) -> dict:
    inscripcion = _normalizar_fechas(data, ('fecha_inscripcion',))
    if isinstance(inscripcion.get('participante'), dict):
        inscripcion['participante'] = _normalizar_participante(inscripcion['participante'])
    return inscripcion


def _contar_participantes(evento: dict) -> int:
    if 'participantes_count' in evento and evento['participantes_count'] is not None:
        return evento['participantes_count']
    if 'total_participantes' in evento and evento['total_participantes'] is not None:
        return evento['total_participantes']
    if isinstance(evento.get('inscripciones'), list):
        return len(evento['inscripciones'])
    if isinstance(evento.get('participantes'), list):
        return len(evento['participantes'])
    return 0


def _normalizar_evento(data: dict) -> dict:
    evento = _normalizar_fechas(data, ('fecha', 'fecha_creacion'))
    if not isinstance(evento.get('deporte'), dict):
        evento['deporte'] = {
            'id': evento.get('deporte_id'),
            'nombre': evento.get('deporte_nombre', ''),
        }
    if isinstance(evento.get('participantes'), list):
        evento['participantes'] = [_normalizar_participante(p) for p in evento['participantes']]
    if isinstance(evento.get('inscripciones'), list):
        evento['inscripciones'] = [_normalizar_inscripcion(ins) for ins in evento['inscripciones']]

    evento['participantes_count'] = _contar_participantes(evento)

    fecha = evento.get('fecha')
    evento['ya_paso'] = isinstance(fecha, datetime) and fecha < timezone.now()
    return evento


def _normalizar_equipo(data: dict) -> dict:
    equipo = _normalizar_fechas(data, ('fecha_creacion',))
    if not isinstance(equipo.get('deporte'), dict):
        equipo['deporte'] = {
            'id': equipo.get('deporte_id'),
            'nombre': equipo.get('deporte_nombre', ''),
        }
    fecha_fund = equipo.get('fecha_fundacion')
    if isinstance(fecha_fund, str) and fecha_fund.strip():
        parsed = parse_date(fecha_fund.strip())
        if parsed is not None:
            equipo['fecha_fundacion'] = parsed
    elif isinstance(fecha_fund, datetime):
        equipo['fecha_fundacion'] = fecha_fund.date()
    return equipo


def _extraer_error_payload(response: requests.Response) -> tuple[str, dict]:
    try:
        payload = response.json()
    except ValueError:
        return (response.text.strip() or f'Error HTTP {response.status_code}', {})

    if not isinstance(payload, dict):
        return (str(payload), {})

    errors = payload.get('errors') if isinstance(payload.get('errors'), dict) else {}
    detail = payload.get('detail') or payload.get('message')
    if not detail and errors:
        primer_campo = next(iter(errors.values()))
        detail = primer_campo[0] if isinstance(primer_campo, list) and primer_campo else str(primer_campo)
    if not detail:
        detail = f'Error al procesar la solicitud (HTTP {response.status_code}).'
    return (str(detail), errors)


class ApiClient:
    """Cliente HTTP REST para la API /api/v1/ del Nivel de Negocio."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        timeout: Optional[float] = None,
        request_id: Optional[str] = None,
        session: Optional[requests.Session] = None,
    ):
        self.base_url = (base_url or settings.BACKEND_API_URL).rstrip('/')
        self.timeout = timeout if timeout is not None else settings.API_TIMEOUT_SECONDS
        self.request_id = request_id or get_current_request_id()
        self.session = session or requests.Session()

    def _headers(self) -> dict[str, str]:
        headers = {'Accept': 'application/json'}
        if self.request_id and self.request_id != '-':
            headers['X-Request-ID'] = self.request_id
        return headers

    def _request(
        self,
        method: str,
        path: str,
        json_data: Optional[dict] = None,
        params: Optional[dict] = None,
    ) -> Any:
        url = f"{self.base_url}/{path.lstrip('/')}"
        try:
            response = self.session.request(
                method=method,
                url=url,
                json=json_data,
                params=params,
                headers=self._headers(),
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            logger.error('Fallo de conexión hacia API de Negocio (%s %s): %s', method, url, exc)
            raise ApiUnavailableError(
                503,
                'No fue posible comunicarse con el servicio de lógica de negocio (PC 2).',
            ) from exc

        if response.status_code == 204:
            return None
        if 200 <= response.status_code < 300:
            return response.json() if response.content else None

        detail, errors = _extraer_error_payload(response)
        if response.status_code == 404:
            raise ApiNotFoundError(404, detail, errors)
        if response.status_code in (400, 409, 422):
            raise ApiValidationError(response.status_code, detail, errors)

        logger.error('Error %s en API de Negocio (%s %s): %s', response.status_code, method, url, detail)
        raise ApiUnavailableError(response.status_code, detail, errors)

    # ==================== RESUMEN ====================

    def obtener_resumen(self) -> dict:
        data = self._request('GET', '/resumen/') or {}
        eventos = [_normalizar_evento(ev) for ev in data.get('eventos_futuros', [])]
        return {
            'total_deportes': data.get('total_deportes', 0),
            'total_eventos': data.get('total_eventos', 0),
            'total_participantes': data.get('total_participantes', 0),
            'total_equipos': data.get('total_equipos', 0),
            'eventos_futuros': eventos,
        }

    # ==================== DEPORTES ====================

    def listar_deportes(self) -> list[dict]:
        data = self._request('GET', '/deportes/') or []
        return [_normalizar_deporte(item) for item in data]

    def obtener_deporte(self, deporte_id: int) -> dict:
        data = self._request('GET', f'/deportes/{deporte_id}/')
        return _normalizar_deporte(data)

    def crear_deporte(self, payload: dict) -> dict:
        data = self._request('POST', '/deportes/', json_data=payload)
        return _normalizar_deporte(data)

    def actualizar_deporte(self, deporte_id: int, payload: dict) -> dict:
        data = self._request('PUT', f'/deportes/{deporte_id}/', json_data=payload)
        return _normalizar_deporte(data)

    def eliminar_deporte(self, deporte_id: int) -> None:
        self._request('DELETE', f'/deportes/{deporte_id}/')

    # ==================== PARTICIPANTES ====================

    def listar_participantes(self) -> list[dict]:
        data = self._request('GET', '/participantes/') or []
        return [_normalizar_participante(item) for item in data]

    def obtener_participante(self, participante_id: int) -> dict:
        data = self._request('GET', f'/participantes/{participante_id}/')
        return _normalizar_participante(data)

    def crear_participante(self, payload: dict) -> dict:
        data = self._request('POST', '/participantes/', json_data=payload)
        return _normalizar_participante(data)

    def actualizar_participante(self, participante_id: int, payload: dict) -> dict:
        data = self._request('PUT', f'/participantes/{participante_id}/', json_data=payload)
        return _normalizar_participante(data)

    def eliminar_participante(self, participante_id: int) -> None:
        self._request('DELETE', f'/participantes/{participante_id}/')

    # ==================== EVENTOS ====================

    def listar_eventos(self, filtro: str = 'todos', deporte_id: Optional[int] = None) -> list[dict]:
        params = {}
        if filtro and filtro != 'todos':
            params['filtro'] = filtro
        if deporte_id:
            params['deporte_id'] = deporte_id
        data = self._request('GET', '/eventos/', params=params or None) or []
        return [_normalizar_evento(item) for item in data]

    def obtener_evento(self, evento_id: int) -> dict:
        data = self._request('GET', f'/eventos/{evento_id}/')
        return _normalizar_evento(data)

    def crear_evento(self, payload: dict) -> dict:
        data = self._request('POST', '/eventos/', json_data=payload)
        return _normalizar_evento(data)

    def actualizar_evento(self, evento_id: int, payload: dict) -> dict:
        data = self._request('PUT', f'/eventos/{evento_id}/', json_data=payload)
        return _normalizar_evento(data)

    def eliminar_evento(self, evento_id: int) -> None:
        self._request('DELETE', f'/eventos/{evento_id}/')

    # ==================== INSCRIPCIONES ====================

    def inscribir_participante(
        self,
        evento_id: int,
        participante_id: int,
        numero_inscripcion: Optional[str] = None,
    ) -> dict:
        payload = {
            'participante_id': participante_id,
            'numero_inscripcion': numero_inscripcion or None,
        }
        return self._request('POST', f'/eventos/{evento_id}/inscripciones/', json_data=payload)

    def desinscribir_participante(self, evento_id: int, participante_id: int) -> None:
        self._request('DELETE', f'/eventos/{evento_id}/inscripciones/{participante_id}/')

    # ==================== EQUIPOS ====================

    def listar_equipos(self, deporte_id: Optional[int] = None) -> list[dict]:
        params = {'deporte_id': deporte_id} if deporte_id else None
        data = self._request('GET', '/equipos/', params=params) or []
        return [_normalizar_equipo(item) for item in data]

    def obtener_equipo(self, equipo_id: int) -> dict:
        data = self._request('GET', f'/equipos/{equipo_id}/')
        return _normalizar_equipo(data)

    def crear_equipo(self, payload: dict) -> dict:
        data = self._request('POST', '/equipos/', json_data=payload)
        return _normalizar_equipo(data)

    def actualizar_equipo(self, equipo_id: int, payload: dict) -> dict:
        data = self._request('PUT', f'/equipos/{equipo_id}/', json_data=payload)
        return _normalizar_equipo(data)

    def eliminar_equipo(self, equipo_id: int) -> None:
        self._request('DELETE', f'/equipos/{equipo_id}/')
