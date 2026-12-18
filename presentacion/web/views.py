"""Vistas HTTP de la Capa de Presentación (PC 1) sobre ApiClient."""

from datetime import date, datetime
from typing import Optional

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .api_client import (
    ApiClient,
    ApiNotFoundError,
    ApiUnavailableError,
    ApiValidationError,
)
from .forms import DeporteForm, EquipoForm, EventoForm, InscripcionForm, ParticipanteForm


def _client(request) -> ApiClient:
    return ApiClient(request_id=getattr(request, 'request_id', None))


def _render_error(request, status_code: int, titulo: str, mensaje: str):
    return render(
        request,
        'eventos/error_servicio.html',
        {'titulo': titulo, 'mensaje': mensaje, 'status_code': status_code},
        status=status_code,
    )


def _aplicar_errores_api(form, exc: ApiValidationError) -> None:
    alias_campos = {'deporte': 'deporte_id', 'participante': 'participante_id'}
    if not exc.errors:
        form.add_error(None, exc.detail)
        return
    for campo, mensajes in exc.errors.items():
        destino = alias_campos.get(campo, campo)
        campo_form = destino if destino in form.fields else None
        lista = mensajes if isinstance(mensajes, list) else [str(mensajes)]
        for texto in lista:
            form.add_error(campo_form, str(texto))


def _formatear_fecha_input(valor) -> str:
    if not isinstance(valor, datetime):
        return ''
    if timezone.is_aware(valor):
        valor = timezone.localtime(valor)
    return valor.strftime('%Y-%m-%dT%H:%M')


def _parse_int_param(raw: Optional[str]) -> Optional[int]:
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


# ==================== SALUD E INICIO ====================

def health(request):
    """Endpoint de salud del contenedor web-ui en PC 1."""
    return JsonResponse({'status': 'ok', 'tier': 'presentacion'})


def home(request):
    """Vista principal con métricas y próximos eventos."""
    try:
        resumen = _client(request).obtener_resumen()
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)
    return render(request, 'eventos/home.html', resumen)


# ==================== VISTAS PARA DEPORTES ====================

def lista_deportes(request):
    try:
        deportes = _client(request).listar_deportes()
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)
    return render(request, 'eventos/lista_deportes.html', {'deportes': deportes})


def crear_deporte(request):
    form = DeporteForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            _client(request).crear_deporte(form.cleaned_data)
            messages.success(request, f'Deporte "{form.cleaned_data["nombre"]}" creado exitosamente.')
            return redirect('eventos:lista_deportes')
        except ApiValidationError as exc:
            _aplicar_errores_api(form, exc)
            messages.error(request, exc.detail)
        except ApiUnavailableError as exc:
            return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    return render(request, 'eventos/crear_deporte.html', {'form': form, 'object': None})


def detalle_deporte(request, pk: int):
    try:
        deporte = _client(request).obtener_deporte(pk)
    except ApiNotFoundError as exc:
        return _render_error(request, 404, 'Deporte no encontrado', exc.detail)
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    return render(
        request,
        'eventos/detalle_deporte.html',
        {'deporte': deporte, 'eventos': deporte.get('eventos', [])},
    )


def editar_deporte(request, pk: int):
    client = _client(request)
    try:
        deporte = client.obtener_deporte(pk)
    except ApiNotFoundError as exc:
        return _render_error(request, 404, 'Deporte no encontrado', exc.detail)
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    initial = {'nombre': deporte.get('nombre', ''), 'descripcion': deporte.get('descripcion') or ''}
    form = DeporteForm(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        try:
            client.actualizar_deporte(pk, form.cleaned_data)
            messages.success(request, 'Deporte actualizado exitosamente.')
            return redirect('eventos:lista_deportes')
        except ApiValidationError as exc:
            _aplicar_errores_api(form, exc)
            messages.error(request, exc.detail)
        except ApiUnavailableError as exc:
            return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    return render(request, 'eventos/crear_deporte.html', {'form': form, 'object': deporte})


def eliminar_deporte(request, pk: int):
    client = _client(request)
    try:
        deporte = client.obtener_deporte(pk)
    except ApiNotFoundError as exc:
        return _render_error(request, 404, 'Deporte no encontrado', exc.detail)
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    if request.method == 'POST':
        try:
            client.eliminar_deporte(pk)
            messages.success(request, 'Deporte eliminado exitosamente.')
        except ApiValidationError as exc:
            messages.error(request, exc.detail)
        except ApiNotFoundError as exc:
            messages.error(request, exc.detail)
        except ApiUnavailableError as exc:
            return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)
        return redirect('eventos:lista_deportes')

    return render(request, 'eventos/eliminar_deporte.html', {'object': deporte})


# ==================== VISTAS PARA PARTICIPANTES ====================

def lista_participantes(request):
    try:
        participantes = _client(request).listar_participantes()
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)
    return render(request, 'eventos/lista_participantes.html', {'participantes': participantes})


def crear_participante(request):
    form = ParticipanteForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            _client(request).crear_participante(form.cleaned_data)
            nombre_completo = f"{form.cleaned_data['nombre']} {form.cleaned_data['apellido']}"
            messages.success(request, f'Participante "{nombre_completo}" creado exitosamente.')
            return redirect('eventos:lista_participantes')
        except ApiValidationError as exc:
            _aplicar_errores_api(form, exc)
            messages.error(request, exc.detail)
        except ApiUnavailableError as exc:
            return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    return render(request, 'eventos/crear_participante.html', {'form': form, 'object': None})


def detalle_participante(request, pk: int):
    try:
        participante = _client(request).obtener_participante(pk)
    except ApiNotFoundError as exc:
        return _render_error(request, 404, 'Participante no encontrado', exc.detail)
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    return render(
        request,
        'eventos/detalle_participante.html',
        {'participante': participante, 'eventos': participante.get('eventos', [])},
    )


def editar_participante(request, pk: int):
    client = _client(request)
    try:
        participante = client.obtener_participante(pk)
    except ApiNotFoundError as exc:
        return _render_error(request, 404, 'Participante no encontrado', exc.detail)
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    initial = {
        'nombre': participante.get('nombre', ''),
        'apellido': participante.get('apellido', ''),
        'email': participante.get('email', ''),
        'telefono': participante.get('telefono') or '',
    }
    form = ParticipanteForm(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        try:
            client.actualizar_participante(pk, form.cleaned_data)
            messages.success(request, 'Participante actualizado exitosamente.')
            return redirect('eventos:lista_participantes')
        except ApiValidationError as exc:
            _aplicar_errores_api(form, exc)
            messages.error(request, exc.detail)
        except ApiUnavailableError as exc:
            return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    return render(request, 'eventos/crear_participante.html', {'form': form, 'object': participante})


def eliminar_participante(request, pk: int):
    client = _client(request)
    try:
        participante = client.obtener_participante(pk)
    except ApiNotFoundError as exc:
        return _render_error(request, 404, 'Participante no encontrado', exc.detail)
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    if request.method == 'POST':
        try:
            client.eliminar_participante(pk)
            messages.success(request, 'Participante eliminado exitosamente.')
        except ApiValidationError as exc:
            messages.error(request, exc.detail)
        except ApiNotFoundError as exc:
            messages.error(request, exc.detail)
        except ApiUnavailableError as exc:
            return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)
        return redirect('eventos:lista_participantes')

    return render(request, 'eventos/eliminar_participante.html', {'object': participante})


# ==================== VISTAS PARA EVENTOS E INSCRIPCIONES ====================

def lista_eventos(request):
    filtro = request.GET.get('filtro', 'todos')
    if filtro not in ('todos', 'futuros', 'pasados'):
        filtro = 'todos'
    deporte_id = _parse_int_param(request.GET.get('deporte_id'))

    client = _client(request)
    try:
        deportes = client.listar_deportes()
        eventos = client.listar_eventos(filtro=filtro, deporte_id=deporte_id)
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    context = {
        'eventos': eventos,
        'deportes': deportes,
        'filtro_actual': filtro,
        'deporte_seleccionado': deporte_id,
    }
    return render(request, 'eventos/lista_eventos.html', context)


def _serializar_evento_payload(cleaned_data: dict) -> dict:
    return {
        'nombre': cleaned_data['nombre'],
        'deporte_id': cleaned_data['deporte_id'],
        'fecha': cleaned_data['fecha'].isoformat(),
        'lugar': cleaned_data['lugar'],
        'descripcion': cleaned_data.get('descripcion') or '',
    }


def crear_evento(request):
    client = _client(request)
    try:
        deportes = client.listar_deportes()
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    form = EventoForm(request.POST or None, deportes=deportes)
    if request.method == 'POST' and form.is_valid():
        try:
            client.crear_evento(_serializar_evento_payload(form.cleaned_data))
            messages.success(request, f'Evento "{form.cleaned_data["nombre"]}" creado exitosamente.')
            return redirect('eventos:lista_eventos')
        except ApiValidationError as exc:
            _aplicar_errores_api(form, exc)
            messages.error(request, exc.detail)
        except ApiUnavailableError as exc:
            return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    return render(request, 'eventos/crear_evento.html', {'form': form, 'object': None})


def detalle_evento(request, pk: int):
    client = _client(request)
    try:
        evento = client.obtener_evento(pk)
        todos_participantes = client.listar_participantes()
    except ApiNotFoundError as exc:
        return _render_error(request, 404, 'Evento no encontrado', exc.detail)
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    inscripciones = evento.get('inscripciones')
    if inscripciones is None:
        inscripciones = [{'participante': p} for p in evento.get('participantes', [])]

    ids_inscritos = {
        ins['participante']['id']
        for ins in inscripciones
        if isinstance(ins.get('participante'), dict) and 'id' in ins['participante']
    }
    disponibles = [p for p in todos_participantes if p['id'] not in ids_inscritos]
    inscripcion_form = InscripcionForm(participantes=disponibles)

    context = {
        'evento': evento,
        'inscripciones': inscripciones,
        'participantes': [ins['participante'] for ins in inscripciones if ins.get('participante')],
        'inscripcion_form': inscripcion_form,
        'participantes_disponibles': disponibles,
    }
    return render(request, 'eventos/detalle_evento.html', context)


def editar_evento(request, pk: int):
    client = _client(request)
    try:
        evento = client.obtener_evento(pk)
        deportes = client.listar_deportes()
    except ApiNotFoundError as exc:
        return _render_error(request, 404, 'Evento no encontrado', exc.detail)
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    deporte_actual = evento.get('deporte', {}).get('id') or evento.get('deporte_id')
    initial = {
        'nombre': evento.get('nombre', ''),
        'deporte_id': str(deporte_actual) if deporte_actual else '',
        'fecha': _formatear_fecha_input(evento.get('fecha')),
        'lugar': evento.get('lugar', ''),
        'descripcion': evento.get('descripcion') or '',
    }
    form = EventoForm(request.POST or None, initial=initial, deportes=deportes)
    if request.method == 'POST' and form.is_valid():
        try:
            client.actualizar_evento(pk, _serializar_evento_payload(form.cleaned_data))
            messages.success(request, 'Evento actualizado exitosamente.')
            return redirect('eventos:lista_eventos')
        except ApiValidationError as exc:
            _aplicar_errores_api(form, exc)
            messages.error(request, exc.detail)
        except ApiUnavailableError as exc:
            return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    return render(request, 'eventos/crear_evento.html', {'form': form, 'object': evento})


def eliminar_evento(request, pk: int):
    client = _client(request)
    try:
        evento = client.obtener_evento(pk)
    except ApiNotFoundError as exc:
        return _render_error(request, 404, 'Evento no encontrado', exc.detail)
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    if request.method == 'POST':
        try:
            client.eliminar_evento(pk)
            messages.success(request, 'Evento eliminado exitosamente.')
        except ApiValidationError as exc:
            messages.error(request, exc.detail)
        except ApiNotFoundError as exc:
            messages.error(request, exc.detail)
        except ApiUnavailableError as exc:
            return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)
        return redirect('eventos:lista_eventos')

    return render(request, 'eventos/eliminar_evento.html', {'object': evento})


@require_POST
def inscribir_participante(request, pk: int):
    """Procesa la inscripción de un participante desde el detalle del evento."""
    client = _client(request)
    try:
        todos_participantes = client.listar_participantes()
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    form = InscripcionForm(request.POST, participantes=todos_participantes)
    if not form.is_valid():
        messages.error(request, 'Seleccione un participante válido para inscribir.')
        return redirect('eventos:detalle_evento', pk=pk)

    try:
        client.inscribir_participante(
            evento_id=pk,
            participante_id=form.cleaned_data['participante_id'],
            numero_inscripcion=form.cleaned_data.get('numero_inscripcion'),
        )
        messages.success(request, 'Participante inscrito exitosamente en el evento.')
    except (ApiValidationError, ApiNotFoundError) as exc:
        messages.error(request, exc.detail)
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    return redirect('eventos:detalle_evento', pk=pk)


@require_POST
def desinscribir_participante(request, pk: int, participante_id: int):
    """Procesa la desinscripción de un participante desde el detalle del evento."""
    try:
        _client(request).desinscribir_participante(evento_id=pk, participante_id=participante_id)
        messages.success(request, 'Participante desinscrito del evento.')
    except (ApiValidationError, ApiNotFoundError) as exc:
        messages.error(request, exc.detail)
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    return redirect('eventos:detalle_evento', pk=pk)


# ==================== VISTAS PARA EQUIPOS ====================

def _serializar_equipo_payload(cleaned_data: dict) -> dict:
    fecha_fundacion = cleaned_data.get('fecha_fundacion')
    return {
        'nombre': cleaned_data['nombre'],
        'deporte_id': cleaned_data['deporte_id'],
        'ciudad': cleaned_data['ciudad'],
        'fecha_fundacion': fecha_fundacion.isoformat() if fecha_fundacion else None,
    }


def _formatear_fecha_solo_input(valor) -> str:
    if isinstance(valor, datetime):
        return valor.date().strftime('%Y-%m-%d')
    if isinstance(valor, date):
        return valor.strftime('%Y-%m-%d')
    return ''


def lista_equipos(request):
    try:
        equipos = _client(request).listar_equipos()
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)
    return render(request, 'eventos/lista_equipos.html', {'equipos': equipos})


def crear_equipo(request):
    client = _client(request)
    try:
        deportes = client.listar_deportes()
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    form = EquipoForm(request.POST or None, deportes=deportes)
    if request.method == 'POST' and form.is_valid():
        try:
            client.crear_equipo(_serializar_equipo_payload(form.cleaned_data))
            messages.success(request, f'Equipo "{form.cleaned_data["nombre"]}" creado exitosamente.')
            return redirect('eventos:lista_equipos')
        except ApiValidationError as exc:
            _aplicar_errores_api(form, exc)
            messages.error(request, exc.detail)
        except ApiUnavailableError as exc:
            return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    return render(request, 'eventos/crear_equipo.html', {'form': form, 'object': None})


def detalle_equipo(request, pk: int):
    try:
        equipo = _client(request).obtener_equipo(pk)
    except ApiNotFoundError as exc:
        return _render_error(request, 404, 'Equipo no encontrado', exc.detail)
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    return render(request, 'eventos/detalle_equipo.html', {'equipo': equipo})


def editar_equipo(request, pk: int):
    client = _client(request)
    try:
        equipo = client.obtener_equipo(pk)
        deportes = client.listar_deportes()
    except ApiNotFoundError as exc:
        return _render_error(request, 404, 'Equipo no encontrado', exc.detail)
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    deporte_actual = equipo.get('deporte', {}).get('id') or equipo.get('deporte_id')
    initial = {
        'nombre': equipo.get('nombre', ''),
        'deporte_id': str(deporte_actual) if deporte_actual else '',
        'ciudad': equipo.get('ciudad', ''),
        'fecha_fundacion': _formatear_fecha_solo_input(equipo.get('fecha_fundacion')),
    }
    form = EquipoForm(request.POST or None, initial=initial, deportes=deportes)
    if request.method == 'POST' and form.is_valid():
        try:
            client.actualizar_equipo(pk, _serializar_equipo_payload(form.cleaned_data))
            messages.success(request, 'Equipo actualizado exitosamente.')
            return redirect('eventos:lista_equipos')
        except ApiValidationError as exc:
            _aplicar_errores_api(form, exc)
            messages.error(request, exc.detail)
        except ApiUnavailableError as exc:
            return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    return render(request, 'eventos/crear_equipo.html', {'form': form, 'object': equipo})


def eliminar_equipo(request, pk: int):
    client = _client(request)
    try:
        equipo = client.obtener_equipo(pk)
    except ApiNotFoundError as exc:
        return _render_error(request, 404, 'Equipo no encontrado', exc.detail)
    except ApiUnavailableError as exc:
        return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)

    if request.method == 'POST':
        try:
            client.eliminar_equipo(pk)
            messages.success(request, 'Equipo eliminado exitosamente.')
        except (ApiValidationError, ApiNotFoundError) as exc:
            messages.error(request, exc.detail)
        except ApiUnavailableError as exc:
            return _render_error(request, 503, 'Servicio de negocio no disponible', exc.detail)
        return redirect('eventos:lista_equipos')

    return render(request, 'eventos/eliminar_equipo.html', {'object': equipo})
