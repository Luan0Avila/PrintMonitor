import pytest
from django.test import override_settings
from django.urls import reverse


@pytest.mark.django_db
def test_home_page_renders_dashboard_template(client):
    response = client.get(reverse("core:home"))

    assert response.status_code == 200
    assert "core/home.html" in [template.name for template in response.templates]
    assert b"PrintMonitor" in response.content
    assert b"Nenhuma impress\xc3\xa3o ativa" in response.content
    assert b'id="notification-list"' in response.content
    assert b'id="notification-count"' in response.content
    assert b"Marcar todas como lidas" in response.content


@pytest.mark.django_db
def test_home_page_provides_printer_and_api_context_without_monitoring_data(client):
    response = client.get(reverse("core:home"))

    assert response.context["printer_name"] == "Creality Ender 3 V3 SE"
    assert response.context["poll_interval"] == 15000
    assert response.context["api_urls"] == {
        "status": "/api/monitoring/status/",
        "temperature": "/api/monitoring/temperature/",
        "temperature_history": "/api/monitoring/temperature/history/",
        "jobs": "/api/monitoring/jobs/",
    }


@pytest.mark.django_db
def test_home_page_renders_camera_when_stream_is_configured(client):
    stream_url = "http://printer-tailnet:8080/webcam/?action=stream"
    with override_settings(OCTOPRINT_CAMERA_STREAM_URL=stream_url):
        response = client.get(reverse("core:home"))

    assert response.status_code == 200
    assert response.context["camera_stream_url"] == stream_url
    assert b"C\xc3\xa2mera da impressora" in response.content
    assert b"Transmiss\xc3\xa3o indispon\xc3\xadvel" in response.content
    assert stream_url.encode() in response.content
    assert b"test-api-key" not in response.content


@pytest.mark.django_db
def test_home_page_explains_missing_camera_configuration(client):
    with override_settings(OCTOPRINT_CAMERA_STREAM_URL=""):
        response = client.get(reverse("core:home"))

    assert response.status_code == 200
    assert response.context["camera_stream_url"] == ""
    assert b"Transmiss\xc3\xa3o n\xc3\xa3o configurada" in response.content
    assert b'id="camera-image"' not in response.content
    assert b'id="camera-refresh" type="button" disabled' in response.content


@pytest.mark.django_db
@pytest.mark.parametrize(
    "stream_url",
    [
        "javascript:alert(1)",
        "https://user:password@camera.example/stream",
        "https://camera.example/stream?apikey=secret",
    ],
)
def test_home_page_rejects_unsafe_camera_urls(client, stream_url):
    with override_settings(OCTOPRINT_CAMERA_STREAM_URL=stream_url):
        response = client.get(reverse("core:home"))

    assert response.status_code == 200
    assert response.context["camera_stream_url"] == ""
    assert b"Transmiss\xc3\xa3o n\xc3\xa3o configurada" in response.content
