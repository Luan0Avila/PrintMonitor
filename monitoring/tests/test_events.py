from unittest.mock import patch

import pytest
from django.test import override_settings

from monitoring.models import Notification, PrintJobHistory
from monitoring.services.email import send_notification_email
from monitoring.services.events import (
    create_notification,
    record_camera_availability,
    record_communication_failure,
    record_connection_observation,
    record_job_transition,
)
from printer.services.octoprint import OctoPrintTimeoutError


@pytest.mark.django_db
def test_create_notification_and_active_event_deduplication():
    first, created = record_communication_failure(), True
    repeated = record_communication_failure()

    assert created is True
    assert repeated.pk == first.pk
    assert Notification.objects.count() == 1
    assert first.severity == Notification.Severity.ERROR


@pytest.mark.django_db
def test_collector_records_communication_failure_once_and_resolves_on_recovery():
    from monitoring.services.collector import collect_printer_data

    with patch("monitoring.services.collector.OctoPrintClient") as client:
        client.return_value.get_dashboard_data.side_effect = OctoPrintTimeoutError(
            "timeout"
        )
        for _ in range(2):
            with pytest.raises(OctoPrintTimeoutError):
                collect_printer_data()

        assert (
            Notification.objects.filter(
                event_type=Notification.EventType.COMMUNICATION_ERROR
            ).count()
            == 1
        )

        client.return_value.get_dashboard_data.side_effect = None
        client.return_value.get_dashboard_data.return_value = {
            "connection": {"connected": True},
            "printer": {"state": "Operational", "flags": {"operational": True}},
            "temperature": {},
            "job": None,
        }
        with (
            patch("monitoring.services.collector.save_temperature_history"),
            patch("monitoring.services.collector.save_printer_state_history"),
        ):
            collect_printer_data()

    notification = Notification.objects.get(
        event_type=Notification.EventType.COMMUNICATION_ERROR
    )
    assert notification.resolved_at is not None


@pytest.mark.django_db
def test_notification_creation_sets_controlled_type_and_unread_state():
    notification, created = create_notification(
        event_type=Notification.EventType.JOB_STARTED,
        severity=Notification.Severity.INFO,
        title="Impressão iniciada",
        description="modelo.gcode",
    )

    assert created is True
    assert notification.read_at is None
    assert notification.resolved_at is None


@pytest.mark.django_db
def test_printer_disconnect_is_deduplicated_and_reconnect_resolves_it():
    disconnected = {"state": "Disconnected", "flags": {}}
    record_connection_observation(False, disconnected)
    record_connection_observation(False, disconnected)

    assert (
        Notification.objects.filter(
            event_type=Notification.EventType.PRINTER_DISCONNECTED
        ).count()
        == 1
    )

    record_connection_observation(True, {"state": "Operational", "flags": {}})
    assert (
        Notification.objects.filter(
            event_type=Notification.EventType.PRINTER_DISCONNECTED,
            resolved_at__isnull=False,
        ).count()
        == 1
    )
    assert (
        Notification.objects.filter(
            event_type=Notification.EventType.PRINTER_RECONNECTED
        ).count()
        == 1
    )


@pytest.mark.django_db
def test_job_start_pause_resume_and_complete_transitions():
    record_job_transition({"file": "part.gcode", "state": "Printing", "progress": 1})
    PrintJobHistory.objects.create(file_name="part.gcode", state="Printing")
    record_job_transition({"file": "part.gcode", "state": "Paused", "progress": 20})
    PrintJobHistory.objects.filter(file_name="part.gcode").update(state="Paused")
    record_job_transition({"file": "part.gcode", "state": "Printing", "progress": 25})
    PrintJobHistory.objects.filter(file_name="part.gcode").update(state="Printing")
    record_job_transition(
        {"file": "part.gcode", "state": "Operational", "progress": 100}
    )
    PrintJobHistory.objects.filter(file_name="part.gcode").update(
        state="Operational", progress=100
    )
    record_job_transition(
        {"file": "part.gcode", "state": "Operational", "progress": 100}
    )

    assert list(
        Notification.objects.order_by("created_at").values_list("event_type", flat=True)
    ) == [
        Notification.EventType.JOB_STARTED,
        Notification.EventType.JOB_PAUSED,
        Notification.EventType.JOB_RESUMED,
        Notification.EventType.JOB_COMPLETED,
    ]


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("state", "expected"),
    [
        ("Cancelled", Notification.EventType.JOB_CANCELLED),
        ("Error", Notification.EventType.JOB_FAILED),
    ],
)
def test_job_cancelled_and_failed_states(state, expected):
    PrintJobHistory.objects.create(file_name="part.gcode", state="Printing")
    record_job_transition({"file": "part.gcode", "state": state})
    PrintJobHistory.objects.filter(file_name="part.gcode").update(state=state)
    record_job_transition({"file": "part.gcode", "state": state})

    assert Notification.objects.filter(event_type=expected).count() == 1


@pytest.mark.django_db
def test_camera_unavailable_deduplicates_and_recovery_resolves():
    first = record_camera_availability(False)
    repeated = record_camera_availability(False)
    assert repeated.pk == first.pk

    record_camera_availability(True)
    assert first.refresh_from_db() is None
    assert first.resolved_at is not None
    assert (
        Notification.objects.filter(
            event_type=Notification.EventType.CAMERA_RECOVERED
        ).count()
        == 1
    )


@pytest.mark.django_db
@override_settings(
    NOTIFICATION_EMAIL_ENABLED=True, NOTIFICATION_EMAIL_RECIPIENTS=["test@example.com"]
)
def test_email_failure_is_recorded_without_raising():
    notification, _ = create_notification(
        event_type=Notification.EventType.JOB_STARTED,
        severity=Notification.Severity.INFO,
        title="Impressão iniciada",
        description="part.gcode",
    )
    with patch("monitoring.services.email.send_mail", side_effect=OSError("offline")):
        sent = send_notification_email(notification)

    assert sent is False
    notification.refresh_from_db()
    assert notification.email_status == Notification.EmailStatus.FAILED
    assert notification.email_error == "OSError"


@pytest.mark.django_db
@override_settings(
    NOTIFICATION_EMAIL_ENABLED=True, NOTIFICATION_EMAIL_RECIPIENTS=["test@example.com"]
)
def test_email_success_is_not_sent_twice():
    notification, _ = create_notification(
        event_type=Notification.EventType.JOB_STARTED,
        severity=Notification.Severity.INFO,
        title="Impressão iniciada",
        description="part.gcode",
    )
    with patch("monitoring.services.email.send_mail", return_value=1) as send_mail:
        assert send_notification_email(notification) is True
        notification.refresh_from_db()
        assert send_notification_email(notification) is False

    send_mail.assert_called_once()
