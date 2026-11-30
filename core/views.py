from urllib.parse import parse_qsl, urlsplit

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
    sensitive_query_keys = {
        "key",
        "api_key",
        "apikey",
        "token",
        "auth",
        "password",
        "secret",
    }
    if parsed.fragment or any(
        key.lower().replace("-", "_") in sensitive_query_keys
        for key, _ in parse_qsl(parsed.query)
    ):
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
        "notification_urls": {
            "list": f"{reverse('notification-list')}?page_size=8",
            "unread_count": reverse("notification-unread-count"),
            "read_all": reverse("notification-read-all"),
            "read_prefix": reverse("notification-list"),
            "camera": reverse("notification-camera"),
        },
    }
    return render(request, "core/home.html", context)
