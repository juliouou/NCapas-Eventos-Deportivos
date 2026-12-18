"""Pruebas unitarias y fitness function arquitectónica del Nivel de Presentación (PC 1)."""

import ast
from datetime import timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.test import SimpleTestCase
from django.urls import reverse
from django.utils import timezone
import requests

from web.api_client import (
    ApiClient,
    ApiNotFoundError,
    ApiUnavailableError,
    ApiValidationError,
)


class ArquitecturaPresentacionFitnessTest(SimpleTestCase):
    """Fitness function que garantiza el aislamiento físico del Nivel de Presentación (ADR-0002/0003)."""

    MODULOS_PROHIBIDOS = (
        'psycopg2',
        'psycopg',
        'sqlite3',
        'django.db',
        'eventos.models',
        'eventos.repositories',
        'eventos.services',
    )

    def _iterar_archivos_python(self) -> list[Path]:
        raiz = Path(settings.BASE_DIR)
        return [p for p in raiz.rglob('*.py') if 'staticfiles' not in p.parts]

    def _extraer_imports(self, archivo: Path) -> list[str]:
        tree = ast.parse(archivo.read_text(encoding='utf-8'), filename=str(archivo))
        nombres = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                nombres.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                nombres.append(node.module)
        return nombres

    def test_no_importa_modulos_de_bd_ni_capas_internas(self):
        violaciones = []
        for archivo in self._iterar_archivos_python():
            for modulo in self._extraer_imports(archivo):
                if any(modulo == prohibido or modulo.startswith(f'{prohibido}.') for prohibido in self.MODULOS_PROHIBIDOS):
                    violaciones.append(f'{archivo.name}: importa {modulo}')
        self.assertEqual(violaciones, [], f'Violaciones de aislamiento en PC 1: {violaciones}')

    def test_configuracion_stateless_sin_base_de_datos(self):
        default_db = settings.DATABASES.get('default', {})
        self.assertIn(default_db.get('ENGINE'), (None, '', 'django.db.backends.dummy'))
        self.assertEqual(settings.SESSION_ENGINE, 'django.contrib.sessions.backends.signed_cookies')

    def test_formularios_no_usan_model_form(self):
        forms_path = Path(settings.BASE_DIR) / 'web' / 'forms.py'
        tree = ast.parse(forms_path.read_text(encoding='utf-8'), filename=str(forms_path))
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                bases = [ast.unparse(base) for base in node.bases]
                self.assertFalse(
                    any('ModelForm' in base for base in bases),
                    f'El formulario {node.name} no debe heredar de ModelForm en PC 1',
                )


class ApiClientTests(SimpleTestCase):
    """Pruebas unitarias para el cliente HTTP REST hacia PC 2."""

    def _mock_response(self, status_code: int, payload=None, content: bytes = b'{}') -> MagicMock:
        resp = MagicMock(spec=requests.Response)
        resp.status_code = status_code
        resp.content = content if status_code != 204 else b''
        resp.json.return_value = payload if payload is not None else {}
        resp.text = ''
        return resp

    def test_propaga_x_request_id_y_normaliza_evento(self):
        fecha_iso = (timezone.now() + timedelta(days=3)).isoformat()
        session = MagicMock(spec=requests.Session)
        session.request.return_value = self._mock_response(
            200,
            payload={
                'id': 1,
                'nombre': 'Copa 10K',
                'deporte': {'id': 2, 'nombre': 'Atletismo'},
                'fecha': fecha_iso,
                'lugar': 'Parque',
                'participantes_count': 1,
            },
        )
        client = ApiClient(base_url='http://pc2:8001/api/v1', request_id='req-123', session=session)
        evento = client.obtener_evento(1)

        self.assertEqual(evento['deporte']['nombre'], 'Atletismo')
        self.assertFalse(evento['ya_paso'])
        kwargs = session.request.call_args.kwargs
        self.assertEqual(kwargs['headers']['X-Request-ID'], 'req-123')

    def test_mapea_total_participantes_de_pc2(self):
        fecha_iso = (timezone.now() + timedelta(days=2)).isoformat()
        session = MagicMock(spec=requests.Session)
        session.request.return_value = self._mock_response(
            200,
            payload=[
                {
                    'id': 3,
                    'nombre': 'Liga Juvenil',
                    'deporte_id': 1,
                    'deporte_nombre': 'Fútbol',
                    'fecha': fecha_iso,
                    'lugar': 'Estadio',
                    'total_participantes': 7,
                },
            ],
        )
        client = ApiClient(base_url='http://pc2:8001/api/v1', session=session)
        eventos = client.listar_eventos()
        self.assertEqual(eventos[0]['participantes_count'], 7)
        self.assertEqual(eventos[0]['deporte']['nombre'], 'Fútbol')

    def test_traduce_404_a_api_not_found(self):
        session = MagicMock(spec=requests.Session)
        session.request.return_value = self._mock_response(404, payload={'detail': 'No encontrado'})
        client = ApiClient(base_url='http://pc2:8001/api/v1', session=session)
        with self.assertRaises(ApiNotFoundError):
            client.obtener_deporte(99)

    def test_traduce_409_a_api_validation_error(self):
        session = MagicMock(spec=requests.Session)
        session.request.return_value = self._mock_response(
            409,
            payload={'detail': 'No se puede eliminar porque tiene eventos asociados'},
        )
        client = ApiClient(base_url='http://pc2:8001/api/v1', session=session)
        with self.assertRaises(ApiValidationError) as ctx:
            client.eliminar_deporte(1)
        self.assertIn('eventos asociados', ctx.exception.detail)

    def test_traduce_fallo_de_red_a_api_unavailable(self):
        session = MagicMock(spec=requests.Session)
        session.request.side_effect = requests.ConnectionError('timeout')
        client = ApiClient(base_url='http://pc2:8001/api/v1', session=session)
        with self.assertRaises(ApiUnavailableError):
            client.listar_deportes()


class PresentacionVistasTests(SimpleTestCase):
    """Pruebas funcionales de vistas y formularios de PC 1 con ApiClient mockeado."""

    def _evento_futuro(self) -> dict:
        futuro = timezone.now() + timedelta(days=5)
        return {
            'id': 10,
            'nombre': 'Torneo Nacional',
            'deporte': {'id': 1, 'nombre': 'Fútbol'},
            'fecha': futuro,
            'lugar': 'Estadio',
            'descripcion': 'Final',
            'fecha_creacion': timezone.now(),
            'participantes_count': 1,
            'ya_paso': False,
            'inscripciones': [
                {
                    'participante': {
                        'id': 5,
                        'nombre': 'Ana',
                        'apellido': 'Pérez',
                        'email': 'ana@example.com',
                        'telefono': '0999',
                        'nombre_completo': 'Ana Pérez',
                    },
                    'numero_inscripcion': 'INS-01',
                },
            ],
        }

    def test_health_responde_200_con_request_id(self):
        resp = self.client.get(reverse('eventos:health'), HTTP_X_REQUEST_ID='trace-abc')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['X-Request-ID'], 'trace-abc')
        self.assertEqual(resp.json()['tier'], 'presentacion')

    @patch('web.views.ApiClient')
    def test_home_renderiza_resumen_y_maneja_503(self, mock_cls):
        mock_cls.return_value.obtener_resumen.return_value = {
            'total_deportes': 2,
            'total_eventos': 3,
            'total_participantes': 4,
            'eventos_futuros': [self._evento_futuro()],
        }
        resp = self.client.get(reverse('eventos:home'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Torneo Nacional')

        mock_cls.return_value.obtener_resumen.side_effect = ApiUnavailableError(503, 'PC 2 caído')
        resp_error = self.client.get(reverse('eventos:home'))
        self.assertEqual(resp_error.status_code, 503)

    @patch('web.views.ApiClient')
    def test_deporte_crud_y_bloqueo_eliminacion_409(self, mock_cls):
        api = mock_cls.return_value
        api.listar_deportes.return_value = [{'id': 1, 'nombre': 'Fútbol', 'descripcion': '', 'fecha_creacion': timezone.now()}]
        resp_list = self.client.get(reverse('eventos:lista_deportes'))
        self.assertEqual(resp_list.status_code, 200)
        self.assertContains(resp_list, 'Fútbol')

        resp_create = self.client.post(reverse('eventos:crear_deporte'), {'nombre': 'Tenis', 'descripcion': ''})
        self.assertRedirects(resp_create, reverse('eventos:lista_deportes'), fetch_redirect_response=False)
        api.crear_deporte.assert_called_once_with({'nombre': 'Tenis', 'descripcion': ''})

        api.obtener_deporte.return_value = {'id': 1, 'nombre': 'Fútbol', 'descripcion': '', 'eventos': []}
        api.eliminar_deporte.side_effect = ApiValidationError(409, 'Tiene eventos asociados')
        resp_del = self.client.post(reverse('eventos:eliminar_deporte', kwargs={'pk': 1}), follow=True)
        self.assertContains(resp_del, 'Tiene eventos asociados')

    @patch('web.views.ApiClient')
    def test_participante_normaliza_email_al_crear(self, mock_cls):
        api = mock_cls.return_value
        resp = self.client.post(
            reverse('eventos:crear_participante'),
            {'nombre': 'Luis', 'apellido': 'Gómez', 'email': '  LUIS@Example.COM ', 'telefono': ''},
        )
        self.assertRedirects(resp, reverse('eventos:lista_participantes'), fetch_redirect_response=False)
        api.crear_participante.assert_called_once_with({
            'nombre': 'Luis',
            'apellido': 'Gómez',
            'email': 'luis@example.com',
            'telefono': None,
        })

    @patch('web.views.ApiClient')
    def test_eventos_filtros_y_rechazo_fecha_pasada(self, mock_cls):
        api = mock_cls.return_value
        api.listar_deportes.return_value = [{'id': 1, 'nombre': 'Fútbol'}]
        api.listar_eventos.return_value = [self._evento_futuro()]

        resp = self.client.get(reverse('eventos:lista_eventos'), {'filtro': 'futuros', 'deporte_id': '1'})
        self.assertEqual(resp.status_code, 200)
        api.listar_eventos.assert_called_once_with(filtro='futuros', deporte_id=1)

        fecha_pasada = (timezone.now() - timedelta(days=2)).strftime('%Y-%m-%dT%H:%M')
        resp_bad = self.client.post(
            reverse('eventos:crear_evento'),
            {'nombre': 'Viejo', 'deporte_id': '1', 'fecha': fecha_pasada, 'lugar': 'Coliseo', 'descripcion': ''},
        )
        self.assertEqual(resp_bad.status_code, 200)
        self.assertContains(resp_bad, 'No se pueden programar eventos en el pasado')
        api.crear_evento.assert_not_called()

    @patch('web.views.ApiClient')
    def test_detalle_evento_inscribir_y_desinscribir(self, mock_cls):
        api = mock_cls.return_value
        api.obtener_evento.return_value = self._evento_futuro()
        api.listar_participantes.return_value = [
            {'id': 5, 'nombre': 'Ana', 'apellido': 'Pérez', 'email': 'ana@example.com'},
            {'id': 6, 'nombre': 'Carlos', 'apellido': 'Ruiz', 'email': 'carlos@example.com'},
        ]

        resp_detail = self.client.get(reverse('eventos:detalle_evento', kwargs={'pk': 10}))
        self.assertEqual(resp_detail.status_code, 200)
        self.assertContains(resp_detail, 'Carlos Ruiz')
        self.assertContains(resp_detail, 'Desinscribir')

        resp_inscribir = self.client.post(
            reverse('eventos:inscribir_participante', kwargs={'pk': 10}),
            {'participante_id': '6', 'numero_inscripcion': 'INS-02'},
        )
        self.assertRedirects(
            resp_inscribir,
            reverse('eventos:detalle_evento', kwargs={'pk': 10}),
            fetch_redirect_response=False,
        )
        api.inscribir_participante.assert_called_once_with(
            evento_id=10,
            participante_id=6,
            numero_inscripcion='INS-02',
        )

        resp_des = self.client.post(
            reverse('eventos:desinscribir_participante', kwargs={'pk': 10, 'participante_id': 5}),
        )
        self.assertRedirects(
            resp_des,
            reverse('eventos:detalle_evento', kwargs={'pk': 10}),
            fetch_redirect_response=False,
        )
        api.desinscribir_participante.assert_called_once_with(evento_id=10, participante_id=5)

    @patch('web.views.ApiClient')
    def test_equipos_crud_y_rechazo_fecha_futura(self, mock_cls):
        api = mock_cls.return_value
        api.listar_deportes.return_value = [{'id': 1, 'nombre': 'Fútbol'}]
        api.listar_equipos.return_value = [
            {
                'id': 4,
                'nombre': 'Leones FC',
                'deporte': {'id': 1, 'nombre': 'Fútbol'},
                'ciudad': 'Loja',
                'fecha_fundacion': None,
            },
        ]

        resp_list = self.client.get(reverse('eventos:lista_equipos'))
        self.assertEqual(resp_list.status_code, 200)
        self.assertContains(resp_list, 'Leones FC')

        resp_create = self.client.post(
            reverse('eventos:crear_equipo'),
            {'nombre': 'Tigres', 'deporte_id': '1', 'ciudad': 'Quito', 'fecha_fundacion': '2020-05-10'},
        )
        self.assertRedirects(resp_create, reverse('eventos:lista_equipos'), fetch_redirect_response=False)
        api.crear_equipo.assert_called_once_with({
            'nombre': 'Tigres',
            'deporte_id': 1,
            'ciudad': 'Quito',
            'fecha_fundacion': '2020-05-10',
        })

        fecha_futura = (timezone.localdate() + timedelta(days=3)).strftime('%Y-%m-%d')
        resp_bad = self.client.post(
            reverse('eventos:crear_equipo'),
            {'nombre': 'Futuro FC', 'deporte_id': '1', 'ciudad': 'Cuenca', 'fecha_fundacion': fecha_futura},
        )
        self.assertEqual(resp_bad.status_code, 200)
        self.assertContains(resp_bad, 'La fecha de fundación no puede estar en el futuro')
