from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("camera/stream/", views.camera_stream, name="camera-stream"),
]
