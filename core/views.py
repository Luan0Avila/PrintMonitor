from urllib.parse import urlsplit

from django.conf import settings
from django.shortcuts import render
from django.urls import reverse


def _camera_stream_url():
    value = getattr(settings, "OCTOPRINT_CAMERA_STREAM_URL", "").strip()
    if not value:
        return ""
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return ""
    if parsed.username is not None or parsed.password is not None:
        return ""
    return value


def home(request):
    context = {
        "printer_name": "Creality Ender 3 V3 SE",
        "camera_stream_url": _camera_stream_url(),
        "poll_interval": 15000,
        "api_urls": {
            "status": reverse("monitoring-status"),
            "temperature": reverse("monitoring-temperature"),
            "temperature_history": reverse("temperature-history"),
            "jobs": reverse("print-job-history"),
        },
    }
    return render(request, "core/home.html", context)
