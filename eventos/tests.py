from datetime import date, timedelta
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from .fitness import verificar_capas_cerradas
from .models import Deporte, Equipo, Evento, Participante
from .services import DeporteService, EquipoService, EventoService, ParticipanteService


class FitnessFunctionTests(TestCase):
    """Verifica la arquitectura de capas cerradas mediante análisis AST."""

    def test_capas_cerradas_sin_violaciones(self):
        violaciones = verificar_capas_cerradas()
        self.assertEqual(violaciones, [], msg=f'Violaciones arquitectónicas: {violaciones}')


class DeporteServiceTests(TestCase):
    """Pruebas unitarias de lógica de negocio para Deporte."""

    def test_crear_y_normalizar_deporte(self):
        deporte = DeporteService.crear('  Fútbol  ', 'Balompié')
        self.assertEqual(deporte.nombre, 'Fútbol')

    def test_rechazar_deporte_vacio_o_duplicado(self):
        DeporteService.crear('Tenis')
        with self.assertRaises(ValidationError):
            DeporteService.crear('   ')
        with self.assertRaises(ValidationError):
            DeporteService.crear('Tenis')

    def test_impedir_eliminar_deporte_con_eventos(self):
        deporte = DeporteService.crear('Natación')
        EventoService.crear(
            nombre='Copa Verano',
            deporte_id=deporte.id,
            fecha=timezone.now() + timedelta(days=5),
            lugar='Piscina Olímpica',
        )
        with self.assertRaises(ValidationError):
            DeporteService.eliminar(deporte.id)

    def test_eliminar_deporte_sin_eventos(self):
        deporte = DeporteService.crear('Ajedrez')
        self.assertTrue(DeporteService.eliminar(deporte.id))
        self.assertIsNone(DeporteService.obtener_por_id(deporte.id))


class ParticipanteServiceTests(TestCase):
    """Pruebas unitarias de lógica de negocio para Participante."""

    def test_crear_normaliza_email(self):
        p = ParticipanteService.crear('  Ana ', ' Pérez ', ' ANA.PEREZ@Example.COM ', '099999')
        self.assertEqual(p.nombre, 'Ana')
        self.assertEqual(p.apellido, 'Pérez')
        self.assertEqual(p.email, 'ana.perez@example.com')

    def test_rechazar_email_duplicado_e_invalido(self):
        ParticipanteService.crear('Luis', 'Gómez', 'luis@correo.com')
        with self.assertRaises(ValidationError):
            ParticipanteService.crear('Otro', 'Usuario', 'LUIS@CORREO.COM')
        with self.assertRaises(ValidationError):
            ParticipanteService.crear('Mal', 'Email', 'correo_sin_arroba')


class EventoServiceTests(TestCase):
    """Pruebas unitarias de lógica de negocio para Evento e Inscripciones."""

    def setUp(self):
        self.deporte = DeporteService.crear('Atletismo')
        self.participante = ParticipanteService.crear('Carlos', 'Ruiz', 'carlos@correo.com')

    def test_rechazar_evento_en_el_pasado(self):
        with self.assertRaises(ValidationError):
            EventoService.crear(
                nombre='Carrera Vieja',
                deporte_id=self.deporte.id,
                fecha=timezone.now() - timedelta(days=1),
                lugar='Estadio',
            )

    def test_inscribir_y_desinscribir_participante(self):
        evento = EventoService.crear(
            nombre='Maratón 10K',
            deporte_id=self.deporte.id,
            fecha=timezone.now() + timedelta(days=10),
            lugar='Parque Central',
        )
        inscripcion = EventoService.inscribir_participante(evento.id, self.participante.id, 'INS-001')
        self.assertEqual(inscripcion.numero_inscripcion, 'INS-001')

        with self.assertRaises(ValidationError):
            EventoService.inscribir_participante(evento.id, self.participante.id)

        self.assertTrue(EventoService.desinscribir_participante(evento.id, self.participante.id))

    def test_impedir_inscripcion_en_evento_pasado(self):
        evento_pasado = Evento.objects.create(
            nombre='Evento Pasado',
            deporte=self.deporte,
            fecha=timezone.now() - timedelta(days=2),
            lugar='Coliseo',
        )
        with self.assertRaises(ValidationError):
            EventoService.inscribir_participante(evento_pasado.id, self.participante.id)


class EquipoServiceTests(TestCase):
    """Pruebas unitarias para la funcionalidad Equipo (GuiaEstudiante.md)."""

    def setUp(self):
        self.deporte = DeporteService.crear('Baloncesto')

    def test_crud_equipo_y_reglas_negocio(self):
        equipo = EquipoService.crear(
            nombre='  Leones FC ',
            deporte_id=self.deporte.id,
            ciudad='  Loja ',
            fecha_fundacion=date(2015, 5, 10),
        )
        self.assertEqual(equipo.nombre, 'Leones FC')
        self.assertEqual(equipo.ciudad, 'Loja')

        with self.assertRaises(ValidationError):
            EquipoService.crear('Leones FC', self.deporte.id, 'Quito')

        with self.assertRaises(ValidationError):
            EquipoService.crear('Futuro FC', self.deporte.id, 'Quito', date.today() + timedelta(days=5))

        actualizado = EquipoService.actualizar(equipo.id, ciudad='Cuenca')
        self.assertEqual(actualizado.ciudad, 'Cuenca')
        self.assertTrue(EquipoService.eliminar(equipo.id))


class RestApiTests(TestCase):
    """Pruebas de integración del contrato REST /api/v1/."""

    def setUp(self):
        self.client = APIClient()
        self.deporte = Deporte.objects.create(nombre='Ciclismo', descripcion='Ruta')
        self.participante = Participante.objects.create(
            nombre='María',
            apellido='López',
            email='maria@correo.com',
        )

    def test_health_y_correlacion_request_id(self):
        res = self.client.get('/api/v1/health/', HTTP_X_REQUEST_ID='req-test-123')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {'status': 'ok', 'database': 'ok'})
        self.assertEqual(res['X-Request-ID'], 'req-test-123')

    def test_resumen_api(self):
        Equipo.objects.create(nombre='Team Andes', deporte=self.deporte, ciudad='Quito')
        res = self.client.get('/api/v1/resumen/')
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data['total_deportes'], 1)
        self.assertEqual(data['total_equipos'], 1)
        self.assertEqual(data['total_participantes'], 1)

    def test_deportes_crud_y_conflicto_eliminacion(self):
        create_res = self.client.post('/api/v1/deportes/', {'nombre': 'Vóley', 'descripcion': 'Sala'}, format='json')
        self.assertEqual(create_res.status_code, 201)
        deporte_id = create_res.json()['id']

        Evento.objects.create(
            nombre='Torneo Vóley',
            deporte_id=deporte_id,
            fecha=timezone.now() + timedelta(days=3),
            lugar='Coliseo',
        )
        del_res = self.client.delete(f'/api/v1/deportes/{deporte_id}/')
        self.assertEqual(del_res.status_code, 409)
        self.assertIn('detail', del_res.json())
        self.assertIn('errors', del_res.json())

    def test_eventos_filtros_e_inscripciones(self):
        fecha_futura = (timezone.now() + timedelta(days=4)).isoformat()
        ev_res = self.client.post(
            '/api/v1/eventos/',
            {
                'nombre': 'Vuelta al Ecuador',
                'deporte_id': self.deporte.id,
                'fecha': fecha_futura,
                'lugar': 'Quito',
                'descripcion': 'Etapa 1',
            },
            format='json',
        )
        self.assertEqual(ev_res.status_code, 201)
        evento_id = ev_res.json()['id']

        bad_filter = self.client.get('/api/v1/eventos/?filtro=invalido')
        self.assertEqual(bad_filter.status_code, 400)

        ins_res = self.client.post(
            f'/api/v1/eventos/{evento_id}/inscripciones/',
            {'participante_id': self.participante.id, 'numero_inscripcion': 'B-10'},
            format='json',
        )
        self.assertEqual(ins_res.status_code, 201)

        dup_res = self.client.post(
            f'/api/v1/eventos/{evento_id}/inscripciones/',
            {'participante_id': self.participante.id},
            format='json',
        )
        self.assertEqual(dup_res.status_code, 409)

        det_res = self.client.get(f'/api/v1/eventos/{evento_id}/')
        self.assertEqual(det_res.status_code, 200)
        self.assertEqual(len(det_res.json()['inscripciones']), 1)

        unsub_res = self.client.delete(f'/api/v1/eventos/{evento_id}/inscripciones/{self.participante.id}/')
        self.assertEqual(unsub_res.status_code, 204)

    def test_equipos_crud_api(self):
        res = self.client.post(
            '/api/v1/equipos/',
            {'nombre': 'Águilas', 'deporte_id': self.deporte.id, 'ciudad': 'Guayaquil'},
            format='json',
        )
        self.assertEqual(res.status_code, 201)
        equipo_id = res.json()['id']

        get_res = self.client.get(f'/api/v1/equipos/{equipo_id}/')
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.json()['nombre'], 'Águilas')

        put_res = self.client.put(
            f'/api/v1/equipos/{equipo_id}/',
            {'nombre': 'Águilas Sur', 'deporte_id': self.deporte.id, 'ciudad': 'Loja'},
            format='json',
        )
        self.assertEqual(put_res.status_code, 200)
        self.assertEqual(put_res.json()['ciudad'], 'Loja')

        del_res = self.client.delete(f'/api/v1/equipos/{equipo_id}/')
        self.assertEqual(del_res.status_code, 204)
        self.assertEqual(self.client.get(f'/api/v1/equipos/{equipo_id}/').status_code, 404)


class WebViewsTests(TestCase):
    """Pruebas de corrección de bugs en vistas HTML (Django 4.2)."""

    def setUp(self):
        self.web_client = Client()
        self.deporte = Deporte.objects.create(nombre='Fútbol Sala')
        self.evento = Evento.objects.create(
            nombre='Torneo Intercolegial',
            deporte=self.deporte,
            fecha=timezone.now() + timedelta(days=7),
            lugar='Coliseo Municipal',
        )

    def test_delete_view_ejecuta_service_y_bloquea_deporte_con_eventos(self):
        url = reverse('eventos:eliminar_deporte', kwargs={'pk': self.deporte.id})
        response = self.web_client.post(url)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Deporte.objects.filter(pk=self.deporte.id).exists())

    def test_detail_view_inexistente_retorna_404(self):
        url = reverse('eventos:detalle_deporte', kwargs={'pk': 99999})
        response = self.web_client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_equipo_views_y_inscripcion_web(self):
        participante = Participante.objects.create(nombre='Pedro', apellido='Sánchez', email='pedro@test.com')
        ins_url = reverse('eventos:inscribir_participante', kwargs={'pk': self.evento.id})
        res = self.web_client.post(ins_url, {'participante_id': participante.id, 'numero_inscripcion': 'W-1'})
        self.assertEqual(res.status_code, 302)
        self.assertEqual(self.evento.participantes.count(), 1)

        crear_eq = reverse('eventos:crear_equipo')
        res_eq = self.web_client.post(
            crear_eq,
            {'nombre': 'Tigres', 'deporte': self.deporte.id, 'ciudad': 'Ambato'},
        )
        self.assertEqual(res_eq.status_code, 302)
        self.assertTrue(Equipo.objects.filter(nombre='Tigres').exists())
