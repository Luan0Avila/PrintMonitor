from unittest.mock import patch

import pytest
import requests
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
    with override_settings(
        OCTOPRINT_URL="http://printer-tailnet:5000",
        OCTOPRINT_CAMERA_STREAM_URL=stream_url,
    ):
        response = client.get(reverse("core:home"))

    assert response.status_code == 200
    assert response.context["camera_stream_url"] == reverse("core:camera-stream")
    assert b"C\xc3\xa2mera da impressora" in response.content
    assert b"Transmiss\xc3\xa3o indispon\xc3\xadvel" in response.content
    assert reverse("core:camera-stream").encode() in response.content
    assert stream_url.encode() not in response.content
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
        "https://user:password@camera.example:8080/stream",
        "https://camera.example:8080/stream?apikey=secret",
    ],
)
def test_home_page_rejects_unsafe_camera_urls(client, stream_url):
    with override_settings(
        OCTOPRINT_URL="https://camera.example:5000",
        OCTOPRINT_CAMERA_STREAM_URL=stream_url,
    ):
        response = client.get(reverse("core:home"))

    assert response.status_code == 200
    assert response.context["camera_stream_url"] == ""
    assert b"Transmiss\xc3\xa3o n\xc3\xa3o configurada" in response.content


@pytest.mark.django_db
@override_settings(
    OCTOPRINT_URL="http://camera.example:5000",
    OCTOPRINT_CAMERA_STREAM_URL="http://camera.example:8080/webcam/?action=stream",
)
def test_camera_proxy_streams_chunks_from_fixed_configured_target(client):
    upstream = patch("core.views.requests.get").start()
    fake_response = upstream.return_value
    fake_response.status_code = 200
    fake_response.headers = {
        "Content-Type": "multipart/x-mixed-replace; boundary=frame"
    }
    fake_response.iter_content.return_value = [b"frame-1", b"", b"frame-2"]

    try:
        response = client.get(reverse("core:camera-stream"))
        body = b"".join(response.streaming_content)
    finally:
        patch.stopall()

    assert response.status_code == 200
    assert response["Content-Type"].startswith("multipart/x-mixed-replace")
    assert response["Cache-Control"].startswith("no-store")
    assert response["X-Accel-Buffering"] == "no"
    assert body == b"frame-1frame-2"
    upstream.assert_called_once_with(
        "http://camera.example:8080/webcam/?action=stream",
        stream=True,
        allow_redirects=False,
        timeout=(3, 20),
        headers={"Accept": "multipart/x-mixed-replace,image/jpeg"},
    )
    fake_response.close.assert_called_once()


@pytest.mark.django_db
@override_settings(
    OCTOPRINT_URL="http://camera.example:5000",
    OCTOPRINT_CAMERA_STREAM_URL="http://camera.example:8080/webcam/?action=stream",
)
def test_camera_proxy_reports_upstream_unavailable_without_leaking_details(client):
    with patch(
        "core.views.requests.get", side_effect=requests.ConnectionError("private host")
    ):
        response = client.get(reverse("core:camera-stream"))

    assert response.status_code == 503
    assert b"Transmiss\xc3\xa3o indispon\xc3\xadvel" in response.content
    assert b"private host" not in response.content


@pytest.mark.django_db
@override_settings(
    OCTOPRINT_URL="http://octoprint.example:5000",
    OCTOPRINT_CAMERA_STREAM_URL="http://other-host.example:8080/webcam/?action=stream",
)
def test_camera_proxy_rejects_targets_outside_octoprint_host(client):
    with patch("core.views.requests.get") as upstream:
        response = client.get(reverse("core:camera-stream"))

    assert response.status_code == 503
    upstream.assert_not_called()
