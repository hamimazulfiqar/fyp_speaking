from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.health),
    path("health/db/", views.health_db),
]

