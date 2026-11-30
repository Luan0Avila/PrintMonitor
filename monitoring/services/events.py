from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from monitoring.models import Notification, PrinterStateHistory, PrintJobHistory

ACTIVE_JOB_STATES = {"Printing", "Paused"}
PERSISTENT_EVENTS = {
    "printer_disconnected": (
        Notification.EventType.PRINTER_DISCONNECTED,
        Notification.Severity.ERROR,
        "Impressora desconectada",
        "O OctoPrint está acessível, mas a impressora não está conectada.",
    ),
    "octoprint_communication": (
        Notification.EventType.COMMUNICATION_ERROR,
        Notification.Severity.ERROR,
        "Falha de comunicação com o OctoPrint",
        "O PrintMonitor não conseguiu obter dados do OctoPrint.",
    ),
    "camera_unavailable": (
        Notification.EventType.CAMERA_UNAVAILABLE,
        Notification.Severity.WARNING,
        "Câmera indisponível",
        "O navegador não conseguiu receber imagens da transmissão.",
    ),
}


def _email_is_configured():
    return bool(
        getattr(settings, "NOTIFICATION_EMAIL_ENABLED", False)
        and getattr(settings, "NOTIFICATION_EMAIL_RECIPIENTS", ())
    )


def create_notification(*, event_type, severity, title, description, active_key=None):
    email_status = (
        Notification.EmailStatus.PENDING
        if _email_is_configured()
        else Notification.EmailStatus.NOT_CONFIGURED
    )
    defaults = {
        "event_type": event_type,
        "severity": severity,
        "title": title,
        "description": description,
        "email_status": email_status,
    }
    if active_key is None:
        notification = Notification.objects.create(**defaults)
        return notification, True

    try:
        with transaction.atomic():
            notification, created = Notification.objects.get_or_create(
                active_key=active_key, defaults=defaults
            )
            return notification, created
    except IntegrityError:
        # Concurrent collection or browser reports may race on the unique key.
        return Notification.objects.get(active_key=active_key), False


def resolve_notification(active_key, *, resolution_event=None):
    notification = Notification.objects.filter(
        active_key=active_key, resolved_at__isnull=True
    ).first()
    if not notification:
        return None
    notification.resolved_at = timezone.now()
    notification.active_key = None
    notification.save(update_fields=("resolved_at", "active_key"))
    if resolution_event:
        event_type, title, description = resolution_event
        create_notification(
            event_type=event_type,
            severity=Notification.Severity.INFO,
            title=title,
            description=description,
        )
    return notification


def mark_notification_read(notification):
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=("read_at",))
    return notification


def mark_all_notifications_read():
    return Notification.objects.filter(read_at__isnull=True).update(
        read_at=timezone.now()
    )


def record_communication_failure():
    event_type, severity, title, description = PERSISTENT_EVENTS[
        "octoprint_communication"
    ]
    return create_notification(
        event_type=event_type,
        severity=severity,
        title=title,
        description=description,
        active_key="octoprint_communication",
    )[0]


def record_connection_observation(connected, printer_data):
    resolve_notification("octoprint_communication")
    event_type, severity, title, description = PERSISTENT_EVENTS["printer_disconnected"]
    if not connected:
        create_notification(
            event_type=event_type,
            severity=severity,
            title=title,
            description=description,
            active_key="printer_disconnected",
        )
        PrinterStateHistory.objects.create(
            state=printer_data.get("state") or "Disconnected",
            flags=printer_data.get("flags") or {},
        )
        return

    resolve_notification(
        "printer_disconnected",
        resolution_event=(
            Notification.EventType.PRINTER_RECONNECTED,
            "Impressora reconectada",
            "A conexão da impressora foi restabelecida.",
        ),
    )


def record_job_transition(job_data):
    job_data = job_data or {}
    file_name = job_data.get("file")
    state = job_data.get("state")
    if not state:
        return

    active_job = None
    if file_name:
        active_job = PrintJobHistory.objects.filter(
            file_name=file_name,
            completed_at__isnull=True,
            state__in=ACTIVE_JOB_STATES,
        ).first()
    elif state not in ACTIVE_JOB_STATES:
        active_job = PrintJobHistory.objects.filter(
            completed_at__isnull=True,
            state__in=ACTIVE_JOB_STATES,
        ).first()
        if active_job:
            file_name = active_job.file_name

    latest_job = (
        PrintJobHistory.objects.filter(file_name=file_name).first()
        if file_name
        else PrintJobHistory.objects.first()
    )

    normalized = str(state).strip().lower()
    progress = job_data.get("progress")
    terminal_type = None
    if normalized in {"cancelled", "canceled"}:
        terminal_type = Notification.EventType.JOB_CANCELLED
    elif normalized in {"failed", "failure", "error"}:
        terminal_type = Notification.EventType.JOB_FAILED
    elif progress is not None:
        try:
            if float(progress) >= 100:
                terminal_type = Notification.EventType.JOB_COMPLETED
        except TypeError, ValueError:
            pass

    if terminal_type:
        if latest_job:
            if terminal_type == Notification.EventType.JOB_COMPLETED:
                if latest_job.completed_at or latest_job.progress >= 100:
                    return
            elif latest_job.state.lower() == normalized:
                return
        if terminal_type == Notification.EventType.JOB_COMPLETED:
            title, severity = "Impressão concluída", Notification.Severity.INFO
            description = f"A impressão {file_name or 'atual'} chegou a 100%."
        elif terminal_type == Notification.EventType.JOB_CANCELLED:
            title, severity = "Impressão cancelada", Notification.Severity.WARNING
            description = f"A impressão {file_name or 'atual'} foi cancelada."
        else:
            title, severity = "Falha na impressão", Notification.Severity.ERROR
            description = (
                f"O OctoPrint reportou falha na impressão {file_name or 'atual'}."
            )
        create_notification(
            event_type=terminal_type,
            severity=severity,
            title=title,
            description=description,
        )
        return

    if state not in ACTIVE_JOB_STATES or not file_name:
        return
    if active_job is None:
        create_notification(
            event_type=Notification.EventType.JOB_STARTED,
            severity=Notification.Severity.INFO,
            title="Impressão iniciada",
            description=f"A impressão {file_name} foi iniciada.",
        )
    elif active_job.state == "Printing" and state == "Paused":
        create_notification(
            event_type=Notification.EventType.JOB_PAUSED,
            severity=Notification.Severity.WARNING,
            title="Impressão pausada",
            description=f"A impressão {file_name} foi pausada.",
        )
    elif active_job.state == "Paused" and state == "Printing":
        create_notification(
            event_type=Notification.EventType.JOB_RESUMED,
            severity=Notification.Severity.INFO,
            title="Impressão retomada",
            description=f"A impressão {file_name} foi retomada.",
        )


def record_camera_availability(available):
    if available:
        return resolve_notification(
            "camera_unavailable",
            resolution_event=(
                Notification.EventType.CAMERA_RECOVERED,
                "Câmera recuperada",
                "A transmissão da câmera voltou a responder.",
            ),
        )
    event_type, severity, title, description = PERSISTENT_EVENTS["camera_unavailable"]
    return create_notification(
        event_type=event_type,
        severity=severity,
        title=title,
        description=description,
        active_key="camera_unavailable",
    )[0]
