from django.urls import include, path

urlpatterns = [
    path("api/speaking/", include("speaking.urls")),
]
