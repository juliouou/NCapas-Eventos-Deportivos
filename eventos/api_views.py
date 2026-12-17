import logging
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from .api_exceptions import format_error_payload
from .exceptions import RecursoNoEncontradoError
from .serializers import (
    DeporteSerializer,
    EquipoSerializer,
    EventoResumenSerializer,
    EventoSerializer,
    InscripcionCreateSerializer,
    InscripcionDetalleSerializer,
    ParticipanteSerializer,
)
from .services import (
    DeporteService,
    EquipoService,
    EventoService,
    ParticipanteService,
    SistemaService,
)

logger = logging.getLogger(__name__)


def _obtener_o_error(servicio_fn, obj_id: int, mensaje: str):
    obj = servicio_fn(obj_id)
    if not obj:
        raise RecursoNoEncontradoError(mensaje)
    return obj


def _parse_int_query(valor: str, nombre_param: str):
    if not valor:
        return None
    if not valor.isdigit():
        raise DjangoValidationError({nombre_param: [f"El parámetro '{nombre_param}' debe ser entero."]})
    return int(valor)


class HealthAPIView(APIView):
    """GET /api/v1/health/ — Verifica conectividad del nodo de negocio con PC 3."""

    def get(self, request):
        try:
            payload = SistemaService.verificar_salud()
            return Response(payload, status=status.HTTP_200_OK)
        except Exception as exc:
            logger.error("Fallo de conexión con nivel de datos: %s", exc)
            return Response(
                format_error_payload(
                    "Nivel de datos no disponible.",
                    {'database': ['No se pudo conectar con PostgreSQL en PC 3.']},
                ),
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )


class ResumenAPIView(APIView):
    """GET /api/v1/resumen/ — Totales globales y próximos 5 eventos futuros."""

    def get(self, request):
        resumen = SistemaService.obtener_resumen()
        return Response({
            'total_deportes': resumen['total_deportes'],
            'total_eventos': resumen['total_eventos'],
            'total_participantes': resumen['total_participantes'],
            'total_equipos': resumen['total_equipos'],
            'eventos_futuros': EventoResumenSerializer(resumen['eventos_futuros'], many=True).data,
        })


class DeporteListCreateAPIView(APIView):
    """GET/POST /api/v1/deportes/"""

    def get(self, request):
        deportes = DeporteService.obtener_todos()
        return Response(DeporteSerializer(deportes, many=True).data)

    def post(self, request):
        serializer = DeporteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        deporte = DeporteService.crear(**serializer.validated_data)
        return Response(DeporteSerializer(deporte).data, status=status.HTTP_201_CREATED)


class DeporteDetailAPIView(APIView):
    """GET/PUT/DELETE /api/v1/deportes/<id>/"""

    def get(self, request, pk: int):
        deporte = _obtener_o_error(DeporteService.obtener_por_id, pk, f"No se encontró el deporte con ID {pk}.")
        data = DeporteSerializer(deporte).data
        data['eventos'] = EventoResumenSerializer(EventoService.obtener_por_deporte(pk), many=True).data
        return Response(data)

    def put(self, request, pk: int):
        serializer = DeporteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        deporte = DeporteService.actualizar(pk, **serializer.validated_data)
        return Response(DeporteSerializer(deporte).data)

    def delete(self, request, pk: int):
        DeporteService.eliminar(pk)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ParticipanteListCreateAPIView(APIView):
    """GET/POST /api/v1/participantes/"""

    def get(self, request):
        participantes = ParticipanteService.obtener_todos()
        return Response(ParticipanteSerializer(participantes, many=True).data)

    def post(self, request):
        serializer = ParticipanteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        participante = ParticipanteService.crear(**serializer.validated_data)
        return Response(ParticipanteSerializer(participante).data, status=status.HTTP_201_CREATED)


class ParticipanteDetailAPIView(APIView):
    """GET/PUT/DELETE /api/v1/participantes/<id>/"""

    def get(self, request, pk: int):
        participante = _obtener_o_error(
            ParticipanteService.obtener_por_id,
            pk,
            f"No se encontró el participante con ID {pk}.",
        )
        data = ParticipanteSerializer(participante).data
        data['eventos'] = EventoResumenSerializer(
            ParticipanteService.obtener_eventos_inscritos(pk),
            many=True,
        ).data
        return Response(data)

    def put(self, request, pk: int):
        serializer = ParticipanteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        participante = ParticipanteService.actualizar(pk, **serializer.validated_data)
        return Response(ParticipanteSerializer(participante).data)

    def delete(self, request, pk: int):
        ParticipanteService.eliminar(pk)
        return Response(status=status.HTTP_204_NO_CONTENT)


class EventoListCreateAPIView(APIView):
    """GET/POST /api/v1/eventos/"""

    def get(self, request):
        filtro = request.query_params.get('filtro', 'todos')
        deporte_id = _parse_int_query(request.query_params.get('deporte_id', '').strip(), 'deporte_id')
        eventos = EventoService.filtrar(filtro=filtro, deporte_id=deporte_id)
        return Response(EventoSerializer(eventos, many=True).data)

    def post(self, request):
        serializer = EventoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        evento = EventoService.crear(**serializer.validated_data)
        return Response(EventoSerializer(evento).data, status=status.HTTP_201_CREATED)


class EventoDetailAPIView(APIView):
    """GET/PUT/DELETE /api/v1/eventos/<id>/"""

    def get(self, request, pk: int):
        evento = _obtener_o_error(EventoService.obtener_por_id, pk, f"No se encontró el evento con ID {pk}.")
        data = EventoSerializer(evento).data
        inscripciones = EventoService.obtener_inscripciones(pk)
        data['inscripciones'] = InscripcionDetalleSerializer(inscripciones, many=True).data
        return Response(data)

    def put(self, request, pk: int):
        serializer = EventoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        evento = EventoService.actualizar(pk, **serializer.validated_data)
        return Response(EventoSerializer(evento).data)

    def delete(self, request, pk: int):
        EventoService.eliminar(pk)
        return Response(status=status.HTTP_204_NO_CONTENT)


class InscripcionCreateAPIView(APIView):
    """POST /api/v1/eventos/<id>/inscripciones/"""

    def post(self, request, pk: int):
        serializer = InscripcionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        inscripcion = EventoService.inscribir_participante(
            evento_id=pk,
            participante_id=serializer.validated_data['participante_id'],
            numero_inscripcion=serializer.validated_data.get('numero_inscripcion'),
        )
        return Response(InscripcionDetalleSerializer(inscripcion).data, status=status.HTTP_201_CREATED)


class InscripcionDeleteAPIView(APIView):
    """DELETE /api/v1/eventos/<id>/inscripciones/<participante_id>/"""

    def delete(self, request, pk: int, participante_id: int):
        EventoService.desinscribir_participante(evento_id=pk, participante_id=participante_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class EquipoListCreateAPIView(APIView):
    """GET/POST /api/v1/equipos/"""

    def get(self, request):
        deporte_id = _parse_int_query(request.query_params.get('deporte_id', '').strip(), 'deporte_id')
        equipos = EquipoService.obtener_por_deporte(deporte_id) if deporte_id is not None else EquipoService.obtener_todos()
        return Response(EquipoSerializer(equipos, many=True).data)

    def post(self, request):
        serializer = EquipoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        equipo = EquipoService.crear(**serializer.validated_data)
        return Response(EquipoSerializer(equipo).data, status=status.HTTP_201_CREATED)


class EquipoDetailAPIView(APIView):
    """GET/PUT/DELETE /api/v1/equipos/<id>/"""

    def get(self, request, pk: int):
        equipo = _obtener_o_error(EquipoService.obtener_por_id, pk, f"No se encontró el equipo con ID {pk}.")
        return Response(EquipoSerializer(equipo).data)

    def put(self, request, pk: int):
        serializer = EquipoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        equipo = EquipoService.actualizar(pk, **serializer.validated_data)
        return Response(EquipoSerializer(equipo).data)

    def delete(self, request, pk: int):
        EquipoService.eliminar(pk)
        return Response(status=status.HTTP_204_NO_CONTENT)
