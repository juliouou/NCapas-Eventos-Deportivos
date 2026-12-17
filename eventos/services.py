from typing import Optional
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from .exceptions import ConflictoNegocioError, RecursoNoEncontradoError
from .models import Deporte, Equipo, Evento, EventoParticipante, Participante
from .repositories import (
    DeporteRepository,
    EquipoRepository,
    EventoRepository,
    ParticipanteRepository,
    SistemaRepository,
)


def _limpiar_texto_obligatorio(valor: Optional[str], mensaje_error: str) -> str:
    if valor is None or not str(valor).strip():
        raise ValidationError(mensaje_error)
    return str(valor).strip()


class SistemaService:
    """Servicio de diagnóstico y resumen del sistema."""

    @staticmethod
    def verificar_salud() -> dict:
        """Verifica conectividad con la base de datos en PC 3."""
        SistemaRepository.check_database()
        return {'status': 'ok', 'database': 'ok'}

    @staticmethod
    def obtener_resumen() -> dict:
        """Devuelve conteos globales y los próximos 5 eventos futuros."""
        return {
            'total_deportes': DeporteRepository.get_all().count(),
            'total_eventos': EventoRepository.get_all().count(),
            'total_participantes': ParticipanteRepository.get_all().count(),
            'total_equipos': EquipoRepository.get_all().count(),
            'eventos_futuros': EventoRepository.get_futuros()[:5],
        }


class DeporteService:
    """Servicio con lógica de negocio para Deporte"""

    @staticmethod
    def obtener_todos():
        """Obtener todos los deportes"""
        return DeporteRepository.get_all()

    @staticmethod
    def obtener_por_id(deporte_id: int) -> Optional[Deporte]:
        """Obtener un deporte por su ID"""
        return DeporteRepository.get_by_id(deporte_id)

    @staticmethod
    @transaction.atomic
    def crear(nombre: str, descripcion: str = None) -> Deporte:
        """Crear un nuevo deporte con validaciones de negocio"""
        nombre_limpio = _limpiar_texto_obligatorio(nombre, "El nombre del deporte es obligatorio")

        if DeporteRepository.get_by_nombre(nombre_limpio):
            raise ValidationError(f"Ya existe un deporte con el nombre '{nombre_limpio}'")

        return DeporteRepository.create(nombre=nombre_limpio, descripcion=descripcion)

    @staticmethod
    @transaction.atomic
    def actualizar(deporte_id: int, nombre: str = None, descripcion: str = None) -> Deporte:
        """Actualizar un deporte existente con validaciones"""
        deporte = DeporteRepository.get_by_id(deporte_id)
        if not deporte:
            raise RecursoNoEncontradoError(f"No se encontró el deporte con ID {deporte_id}")

        if nombre is not None:
            nombre = _limpiar_texto_obligatorio(nombre, "El nombre del deporte no puede estar vacío")
            deporte_existente = DeporteRepository.get_by_nombre(nombre)
            if deporte_existente and deporte_existente.id != deporte_id:
                raise ValidationError(f"Ya existe otro deporte con el nombre '{nombre}'")

        return DeporteRepository.update(deporte, nombre=nombre, descripcion=descripcion)

    @staticmethod
    @transaction.atomic
    def eliminar(deporte_id: int) -> bool:
        """Eliminar un deporte con validaciones de negocio"""
        deporte = DeporteRepository.get_by_id(deporte_id)
        if not deporte:
            raise RecursoNoEncontradoError(f"No se encontró el deporte con ID {deporte_id}")

        if EventoRepository.get_by_deporte(deporte_id).exists():
            raise ConflictoNegocioError(
                f"No se puede eliminar el deporte '{deporte.nombre}' porque tiene eventos asociados"
            )

        return DeporteRepository.delete(deporte_id)


class ParticipanteService:
    """Servicio con lógica de negocio para Participante"""

    @staticmethod
    def obtener_todos():
        """Obtener todos los participantes"""
        return ParticipanteRepository.get_all()

    @staticmethod
    def obtener_por_id(participante_id: int) -> Optional[Participante]:
        """Obtener un participante por su ID"""
        return ParticipanteRepository.get_by_id(participante_id)

    @staticmethod
    def obtener_eventos_inscritos(participante_id: int):
        """Obtener eventos en los que está inscrito el participante."""
        return ParticipanteRepository.get_eventos_inscritos(participante_id)

    @staticmethod
    def _normalizar_email(email: str, excluir_id: Optional[int] = None) -> str:
        email_limpio = _limpiar_texto_obligatorio(email, "El email es obligatorio").lower()
        if '@' not in email_limpio or '.' not in email_limpio.split('@')[-1]:
            raise ValidationError("El email no tiene un formato válido")

        existente = ParticipanteRepository.get_by_email(email_limpio)
        if existente and existente.id != excluir_id:
            raise ValidationError(f"Ya existe un participante con el email '{email_limpio}'")
        return email_limpio

    @staticmethod
    @transaction.atomic
    def crear(nombre: str, apellido: str, email: str, telefono: str = None) -> Participante:
        """Crear un nuevo participante con validaciones de negocio"""
        nombre_limpio = _limpiar_texto_obligatorio(nombre, "El nombre es obligatorio")
        apellido_limpio = _limpiar_texto_obligatorio(apellido, "El apellido es obligatorio")
        email_limpio = ParticipanteService._normalizar_email(email)

        return ParticipanteRepository.create(
            nombre=nombre_limpio,
            apellido=apellido_limpio,
            email=email_limpio,
            telefono=telefono.strip() if telefono else None
        )

    @staticmethod
    @transaction.atomic
    def actualizar(participante_id: int, nombre: str = None, apellido: str = None,
                   email: str = None, telefono: str = None) -> Participante:
        """Actualizar un participante existente con validaciones"""
        participante = ParticipanteRepository.get_by_id(participante_id)
        if not participante:
            raise RecursoNoEncontradoError(f"No se encontró el participante con ID {participante_id}")

        if nombre is not None:
            nombre = _limpiar_texto_obligatorio(nombre, "El nombre no puede estar vacío")
        if apellido is not None:
            apellido = _limpiar_texto_obligatorio(apellido, "El apellido no puede estar vacío")
        if email is not None:
            email = ParticipanteService._normalizar_email(email, excluir_id=participante_id)

        telefono_limpio = telefono.strip() if telefono is not None else None
        return ParticipanteRepository.update(
            participante,
            nombre=nombre,
            apellido=apellido,
            email=email,
            telefono=telefono_limpio
        )

    @staticmethod
    @transaction.atomic
    def eliminar(participante_id: int) -> bool:
        """Eliminar un participante con validaciones de negocio"""
        participante = ParticipanteRepository.get_by_id(participante_id)
        if not participante:
            raise RecursoNoEncontradoError(f"No se encontró el participante con ID {participante_id}")

        return ParticipanteRepository.delete(participante_id)


class EventoService:
    """Servicio con lógica de negocio para Evento"""

    FILTROS_VALIDOS = ('todos', 'futuros', 'pasados')

    @staticmethod
    def obtener_todos():
        """Obtener todos los eventos"""
        return EventoRepository.get_all()

    @staticmethod
    def obtener_por_id(evento_id: int) -> Optional[Evento]:
        """Obtener un evento por su ID"""
        return EventoRepository.get_by_id(evento_id)

    @staticmethod
    def obtener_futuros():
        """Obtener eventos futuros"""
        return EventoRepository.get_futuros()

    @staticmethod
    def obtener_pasados():
        """Obtener eventos pasados"""
        return EventoRepository.get_pasados()

    @staticmethod
    def obtener_por_deporte(deporte_id: int):
        """Obtener eventos filtrados por deporte"""
        return EventoRepository.get_by_deporte(deporte_id)

    @staticmethod
    def filtrar(filtro: str = 'todos', deporte_id: Optional[int] = None):
        """Filtrar eventos por temporalidad (todos|futuros|pasados) y/o deporte."""
        filtro_norm = (filtro or 'todos').strip().lower()
        if filtro_norm not in EventoService.FILTROS_VALIDOS:
            raise ValidationError(
                f"Filtro inválido '{filtro}'. Valores permitidos: todos, futuros, pasados."
            )
        return EventoRepository.get_filtrados(filtro=filtro_norm, deporte_id=deporte_id)

    @staticmethod
    def obtener_inscripciones(evento_id: int):
        """Obtener inscripciones detalladas de un evento."""
        return EventoRepository.get_inscripciones(evento_id)

    @staticmethod
    def _validar_deporte(deporte_id: int) -> Deporte:
        deporte = DeporteRepository.get_by_id(deporte_id)
        if not deporte:
            raise ValidationError(f"No se encontró el deporte con ID {deporte_id}")
        return deporte

    @staticmethod
    @transaction.atomic
    def crear(nombre: str, deporte_id: int, fecha, lugar: str, descripcion: str = None) -> Evento:
        """Crear un nuevo evento con validaciones de negocio"""
        nombre_limpio = _limpiar_texto_obligatorio(nombre, "El nombre del evento es obligatorio")
        lugar_limpio = _limpiar_texto_obligatorio(lugar, "El lugar del evento es obligatorio")
        EventoService._validar_deporte(deporte_id)

        if not fecha:
            raise ValidationError("La fecha del evento es obligatoria")
        if fecha < timezone.now():
            raise ValidationError("No se pueden crear eventos en el pasado")

        return EventoRepository.create(
            nombre=nombre_limpio,
            deporte_id=deporte_id,
            fecha=fecha,
            lugar=lugar_limpio,
            descripcion=descripcion
        )

    @staticmethod
    @transaction.atomic
    def actualizar(evento_id: int, nombre: str = None, deporte_id: int = None,
                   fecha=None, lugar: str = None, descripcion: str = None) -> Evento:
        """Actualizar un evento existente con validaciones"""
        evento = EventoRepository.get_by_id(evento_id)
        if not evento:
            raise RecursoNoEncontradoError(f"No se encontró el evento con ID {evento_id}")

        if nombre is not None:
            nombre = _limpiar_texto_obligatorio(nombre, "El nombre del evento no puede estar vacío")
        if lugar is not None:
            lugar = _limpiar_texto_obligatorio(lugar, "El lugar del evento no puede estar vacío")
        if deporte_id is not None:
            EventoService._validar_deporte(deporte_id)
        if fecha is not None and fecha < timezone.now():
            raise ValidationError("No se puede cambiar la fecha del evento al pasado")

        return EventoRepository.update(
            evento,
            nombre=nombre,
            deporte_id=deporte_id,
            fecha=fecha,
            lugar=lugar,
            descripcion=descripcion
        )

    @staticmethod
    @transaction.atomic
    def eliminar(evento_id: int) -> bool:
        """Eliminar un evento con validaciones de negocio"""
        evento = EventoRepository.get_by_id(evento_id)
        if not evento:
            raise RecursoNoEncontradoError(f"No se encontró el evento con ID {evento_id}")

        return EventoRepository.delete(evento_id)

    @staticmethod
    @transaction.atomic
    def inscribir_participante(evento_id: int, participante_id: int,
                               numero_inscripcion: str = None) -> EventoParticipante:
        """Inscribir un participante a un evento con validaciones"""
        evento = EventoRepository.get_by_id(evento_id)
        if not evento:
            raise RecursoNoEncontradoError(f"No se encontró el evento con ID {evento_id}")

        participante = ParticipanteRepository.get_by_id(participante_id)
        if not participante:
            raise RecursoNoEncontradoError(f"No se encontró el participante con ID {participante_id}")

        if EventoRepository.esta_inscrito(evento_id, participante_id):
            raise ConflictoNegocioError(
                f"El participante '{participante.nombre_completo}' ya está inscrito en este evento"
            )

        if evento.fecha < timezone.now():
            raise ValidationError("No se pueden inscribir participantes a eventos pasados")

        num = numero_inscripcion.strip() if numero_inscripcion else None
        return EventoRepository.agregar_participante(evento_id, participante_id, num)

    @staticmethod
    @transaction.atomic
    def desinscribir_participante(evento_id: int, participante_id: int) -> bool:
        """Desinscribir un participante de un evento"""
        evento = EventoRepository.get_by_id(evento_id)
        if not evento:
            raise RecursoNoEncontradoError(f"No se encontró el evento con ID {evento_id}")

        participante = ParticipanteRepository.get_by_id(participante_id)
        if not participante:
            raise RecursoNoEncontradoError(f"No se encontró el participante con ID {participante_id}")

        removido = EventoRepository.remover_participante(evento_id, participante_id)
        if not removido:
            raise RecursoNoEncontradoError(
                f"El participante con ID {participante_id} no está inscrito en el evento {evento_id}"
            )
        return True


class EquipoService:
    """Servicio con lógica de negocio para Equipo (GuiaEstudiante.md)"""

    @staticmethod
    def obtener_todos():
        """Obtener todos los equipos"""
        return EquipoRepository.get_all()

    @staticmethod
    def obtener_por_id(equipo_id: int) -> Optional[Equipo]:
        """Obtener un equipo por su ID"""
        return EquipoRepository.get_by_id(equipo_id)

    @staticmethod
    def obtener_por_deporte(deporte_id: int):
        """Obtener equipos filtrados por deporte"""
        return EquipoRepository.get_by_deporte(deporte_id)

    @staticmethod
    def _validar_fecha_fundacion(fecha_fundacion) -> None:
        if fecha_fundacion and fecha_fundacion > timezone.localdate():
            raise ValidationError("La fecha de fundación no puede estar en el futuro")

    @staticmethod
    @transaction.atomic
    def crear(nombre: str, deporte_id: int, ciudad: str, fecha_fundacion=None) -> Equipo:
        """Crear un nuevo equipo con validaciones de negocio"""
        nombre_limpio = _limpiar_texto_obligatorio(nombre, "El nombre del equipo es obligatorio")
        ciudad_limpia = _limpiar_texto_obligatorio(ciudad, "La ciudad del equipo es obligatoria")

        deporte = DeporteRepository.get_by_id(deporte_id)
        if not deporte:
            raise ValidationError(f"No se encontró el deporte con ID {deporte_id}")

        if EquipoRepository.get_by_nombre(nombre_limpio):
            raise ValidationError(f"Ya existe un equipo con el nombre '{nombre_limpio}'")

        EquipoService._validar_fecha_fundacion(fecha_fundacion)

        return EquipoRepository.create(
            nombre=nombre_limpio,
            deporte_id=deporte_id,
            ciudad=ciudad_limpia,
            fecha_fundacion=fecha_fundacion
        )

    @staticmethod
    @transaction.atomic
    def actualizar(equipo_id: int, nombre: str = None, deporte_id: int = None,
                   ciudad: str = None, fecha_fundacion=None) -> Equipo:
        """Actualizar un equipo existente con validaciones"""
        equipo = EquipoRepository.get_by_id(equipo_id)
        if not equipo:
            raise RecursoNoEncontradoError(f"No se encontró el equipo con ID {equipo_id}")

        if nombre is not None:
            nombre = _limpiar_texto_obligatorio(nombre, "El nombre del equipo no puede estar vacío")
            existente = EquipoRepository.get_by_nombre(nombre)
            if existente and existente.id != equipo_id:
                raise ValidationError(f"Ya existe otro equipo con el nombre '{nombre}'")

        if ciudad is not None:
            ciudad = _limpiar_texto_obligatorio(ciudad, "La ciudad del equipo no puede estar vacía")

        if deporte_id is not None:
            deporte = DeporteRepository.get_by_id(deporte_id)
            if not deporte:
                raise ValidationError(f"No se encontró el deporte con ID {deporte_id}")

        EquipoService._validar_fecha_fundacion(fecha_fundacion)

        return EquipoRepository.update(
            equipo,
            nombre=nombre,
            deporte_id=deporte_id,
            ciudad=ciudad,
            fecha_fundacion=fecha_fundacion
        )

    @staticmethod
    @transaction.atomic
    def eliminar(equipo_id: int) -> bool:
        """Eliminar un equipo con validaciones de negocio"""
        equipo = EquipoRepository.get_by_id(equipo_id)
        if not equipo:
            raise RecursoNoEncontradoError(f"No se encontró el equipo con ID {equipo_id}")

        return EquipoRepository.delete(equipo_id)
