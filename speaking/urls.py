from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.health),
    path("health/db/", views.health_db),
    path("me/", views.me),
    path("books/", views.book_list),
    path("tests/", views.test_catalog),
    path("tests/random/", views.random_test),
    path("tests/<int:test_id>/", views.test_detail),
    path("progress/", views.my_progress),
    path("sessions/", views.sessions_collection),
    path("sessions/<int:session_id>/", views.session_detail),
    path("sessions/<int:session_id>/answers/", views.submit_answer),
    path("sessions/<int:session_id>/answers/<int:step_index>/", views.answer_detail),
    path("sessions/<int:session_id>/finish/", views.finish_session),
    path("sessions/<int:session_id>/score/", views.session_score),
    path("sessions/<int:session_id>/score/retry/", views.retry_score),
]
