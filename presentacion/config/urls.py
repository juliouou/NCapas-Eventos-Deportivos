"""Enrutamiento raíz del servicio de presentación (PC 1)."""

from django.urls import include, path

urlpatterns = [
    path('', include('web.urls')),
]
