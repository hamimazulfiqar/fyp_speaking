from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.health),
    path("health/db/", views.health_db),
    path("me/", views.me),
    path("books/", views.book_list),
    path("tests/random/", views.random_test),
    path("tests/<int:test_id>/", views.test_detail),
]
