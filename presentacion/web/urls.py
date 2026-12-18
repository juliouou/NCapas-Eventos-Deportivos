"""Enrutamiento de URLs de la Capa de Presentación (PC 1)."""

from django.urls import path
from . import views

app_name = 'eventos'

urlpatterns = [
    # Salud e Inicio
    path('', views.home, name='home'),
    path('health/', views.health, name='health'),

    # Deportes
    path('deportes/', views.lista_deportes, name='lista_deportes'),
    path('deportes/crear/', views.crear_deporte, name='crear_deporte'),
    path('deportes/<int:pk>/', views.detalle_deporte, name='detalle_deporte'),
    path('deportes/<int:pk>/editar/', views.editar_deporte, name='editar_deporte'),
    path('deportes/<int:pk>/eliminar/', views.eliminar_deporte, name='eliminar_deporte'),

    # Participantes
    path('participantes/', views.lista_participantes, name='lista_participantes'),
    path('participantes/crear/', views.crear_participante, name='crear_participante'),
    path('participantes/<int:pk>/', views.detalle_participante, name='detalle_participante'),
    path('participantes/<int:pk>/editar/', views.editar_participante, name='editar_participante'),
    path('participantes/<int:pk>/eliminar/', views.eliminar_participante, name='eliminar_participante'),

    # Eventos e Inscripciones
    path('eventos/', views.lista_eventos, name='lista_eventos'),
    path('eventos/crear/', views.crear_evento, name='crear_evento'),
    path('eventos/<int:pk>/', views.detalle_evento, name='detalle_evento'),
    path('eventos/<int:pk>/editar/', views.editar_evento, name='editar_evento'),
    path('eventos/<int:pk>/eliminar/', views.eliminar_evento, name='eliminar_evento'),
    path('eventos/<int:pk>/inscribir/', views.inscribir_participante, name='inscribir_participante'),
    path(
        'eventos/<int:pk>/desinscribir/<int:participante_id>/',
        views.desinscribir_participante,
        name='desinscribir_participante',
    ),

    # Equipos
    path('equipos/', views.lista_equipos, name='lista_equipos'),
    path('equipos/crear/', views.crear_equipo, name='crear_equipo'),
    path('equipos/<int:pk>/', views.detalle_equipo, name='detalle_equipo'),
    path('equipos/<int:pk>/editar/', views.editar_equipo, name='editar_equipo'),
    path('equipos/<int:pk>/eliminar/', views.eliminar_equipo, name='eliminar_equipo'),
]
