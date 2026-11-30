from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from monitoring.models import Notification
from monitoring.services.events import create_notification


def create_test_notification(title):
    return create_notification(
        event_type=Notification.EventType.JOB_STARTED,
        severity=Notification.Severity.INFO,
        title=title,
        description=f"Descrição de {title}",
    )[0]


@pytest.mark.django_db
def test_notifications_list_is_paginated_and_newest_first():
    first = create_test_notification("Primeira")
    second = create_test_notification("Segunda")
    third = create_test_notification("Terceira")
    Notification.objects.filter(pk=first.pk).update(
        created_at=timezone.now() - timedelta(days=1)
    )

    response = APIClient().get(reverse("notification-list"), {"page_size": 2})

    assert response.status_code == 200
    assert response.data["count"] == 3
    assert [item["id"] for item in response.data["results"]] == [third.pk, second.pk]
    assert response.data["next"] is not None


@pytest.mark.django_db
def test_notification_detail_unread_count_and_mark_read():
    notification = create_test_notification("Alerta")
    client = APIClient(enforce_csrf_checks=True)
    client.get("/")
    token = client.cookies["csrftoken"].value

    assert client.get(reverse("notification-unread-count")).data == {"count": 1}
    detail = client.get(reverse("notification-detail", args=[notification.pk]))
    assert detail.status_code == 200
    assert detail.data["is_read"] is False

    marked = client.post(
        reverse("notification-read", args=[notification.pk]),
        HTTP_X_CSRFTOKEN=token,
    )
    assert marked.status_code == 200
    assert marked.data["is_read"] is True
    assert client.get(reverse("notification-unread-count")).data == {"count": 0}


@pytest.mark.django_db
def test_mark_all_notifications_read():
    create_test_notification("Um")
    create_test_notification("Dois")

    client = APIClient(enforce_csrf_checks=True)
    client.get("/")
    response = client.post(
        reverse("notification-read-all"),
        HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
    )

    assert response.status_code == 200
    assert response.data["updated"] == 2
    assert Notification.objects.filter(read_at__isnull=True).count() == 0


@pytest.mark.django_db
def test_camera_event_requires_csrf_and_records_availability():
    client = APIClient(enforce_csrf_checks=True)
    client.get("/")
    token = client.cookies["csrftoken"].value
    url = reverse("notification-camera")

    rejected = client.post(url, {"available": False}, format="json")
    accepted = client.post(
        url,
        {"available": False},
        format="json",
        HTTP_X_CSRFTOKEN=token,
    )

    assert rejected.status_code == 403
    assert accepted.status_code == 204
    assert (
        Notification.objects.filter(
            event_type=Notification.EventType.CAMERA_UNAVAILABLE
        ).count()
        == 1
    )
