import logging
from urllib.parse import parse_qsl, urlsplit

import requests
from django.conf import settings
from django.http import HttpResponse, StreamingHttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET

logger = logging.getLogger(__name__)


def _camera_stream_url():
    value = getattr(settings, "OCTOPRINT_CAMERA_STREAM_URL", "").strip()
    if not value:
        return ""
    try:
        parsed = urlsplit(value)
        octoprint = urlsplit(getattr(settings, "OCTOPRINT_URL", ""))
        port = parsed.port
        octoprint_port = octoprint.port
    except ValueError:
        return ""
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return ""
    if (
        not parsed.hostname
        or parsed.hostname.lower() != (octoprint.hostname or "").lower()
    ):
        return ""
    if parsed.username is not None or parsed.password is not None:
        return ""
    allowed_ports = {None, 80, 443, 8080, octoprint_port}
    if port not in allowed_ports:
        return ""
    sensitive_terms = ("key", "token", "auth", "password", "secret", "credential")
    if parsed.fragment or any(
        any(term in key.lower().replace("-", "_") for term in sensitive_terms)
        for key, _ in parse_qsl(parsed.query)
    ):
        return ""
    return value


@require_GET
def camera_stream(request):
    upstream_url = _camera_stream_url()
    if not upstream_url:
        return HttpResponse("Transmissão não configurada.", status=503)

    upstream = None
    try:
        upstream = requests.get(
            upstream_url,
            stream=True,
            allow_redirects=False,
            timeout=(3, 20),
            headers={"Accept": "multipart/x-mixed-replace,image/jpeg"},
        )
    except requests.RequestException as error:
        logger.warning(
            "Não foi possível abrir o stream da câmera (%s).", type(error).__name__
        )
        return HttpResponse("Transmissão indisponível.", status=503)

    content_type = upstream.headers.get("Content-Type", "")
    if upstream.status_code != 200 or not content_type.lower().startswith(
        ("multipart/x-mixed-replace", "image/jpeg")
    ):
        upstream.close()
        return HttpResponse("Transmissão indisponível.", status=502)

    def stream_chunks():
        try:
            for chunk in upstream.iter_content(chunk_size=8192):
                if chunk:
                    yield chunk
        except requests.RequestException as error:
            logger.warning(
                "A transmissão da câmera foi interrompida (%s).", type(error).__name__
            )
        finally:
            upstream.close()

    response = StreamingHttpResponse(stream_chunks(), content_type=content_type)
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response["X-Accel-Buffering"] = "no"
    return response


def home(request):
    context = {
        "printer_name": "Creality Ender 3 V3 SE",
        "camera_stream_url": (
            reverse("core:camera-stream") if _camera_stream_url() else ""
        ),
        "poll_interval": 15000,
        "api_urls": {
            "status": reverse("monitoring-status"),
            "temperature": reverse("monitoring-temperature"),
            "temperature_history": reverse("temperature-history"),
            "jobs": reverse("print-job-history"),
        },
        "notification_urls": {
            "list": f"{reverse('notification-list')}?page_size=8",
            "unread_count": reverse("notification-unread-count"),
            "read_all": reverse("notification-read-all"),
            "read_prefix": reverse("notification-list"),
            "camera": reverse("notification-camera"),
        },
    }
    return render(request, "core/home.html", context)
