from django.urls import path
from . import api_views

app_name = 'eventos_api'

urlpatterns = [
    path('health/', api_views.HealthAPIView.as_view(), name='health'),
    path('resumen/', api_views.ResumenAPIView.as_view(), name='resumen'),

    # Deportes
    path('deportes/', api_views.DeporteListCreateAPIView.as_view(), name='deportes_list_create'),
    path('deportes/<int:pk>/', api_views.DeporteDetailAPIView.as_view(), name='deportes_detail'),

    # Participantes
    path('participantes/', api_views.ParticipanteListCreateAPIView.as_view(), name='participantes_list_create'),
    path('participantes/<int:pk>/', api_views.ParticipanteDetailAPIView.as_view(), name='participantes_detail'),

    # Eventos
    path('eventos/', api_views.EventoListCreateAPIView.as_view(), name='eventos_list_create'),
    path('eventos/<int:pk>/', api_views.EventoDetailAPIView.as_view(), name='eventos_detail'),
    path(
        'eventos/<int:pk>/inscripciones/',
        api_views.InscripcionCreateAPIView.as_view(),
        name='eventos_inscripciones_create',
    ),
    path(
        'eventos/<int:pk>/inscripciones/<int:participante_id>/',
        api_views.InscripcionDeleteAPIView.as_view(),
        name='eventos_inscripciones_delete',
    ),

    # Equipos
    path('equipos/', api_views.EquipoListCreateAPIView.as_view(), name='equipos_list_create'),
    path('equipos/<int:pk>/', api_views.EquipoDetailAPIView.as_view(), name='equipos_detail'),
]
