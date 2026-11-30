import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from monitoring.models import Notification

logger = logging.getLogger(__name__)


def send_notification_email(notification, *, retry_failed=False):
    allowed_statuses = [Notification.EmailStatus.PENDING]
    if retry_failed:
        allowed_statuses.append(Notification.EmailStatus.FAILED)
    if notification.email_status not in allowed_statuses:
        return False

    recipients = getattr(settings, "NOTIFICATION_EMAIL_RECIPIENTS", ())
    if not getattr(settings, "NOTIFICATION_EMAIL_ENABLED", False) or not recipients:
        notification.email_status = Notification.EmailStatus.NOT_CONFIGURED
        notification.save(update_fields=("email_status",))
        return False

    claimed = Notification.objects.filter(
        pk=notification.pk,
        email_status__in=allowed_statuses,
    ).update(
        email_status=Notification.EmailStatus.SENDING,
        email_attempted_at=timezone.now(),
        email_error="",
    )
    if not claimed:
        return False
    notification.refresh_from_db()
    try:
        sent = send_mail(
            subject=f"PrintMonitor: {notification.title}",
            message=(
                f"{notification.description}\n\n"
                f"Evento registrado em {notification.created_at:%d/%m/%Y %H:%M:%S %Z}."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipients,
            fail_silently=False,
        )
        if not sent:
            raise RuntimeError("O backend não confirmou o envio.")
    except Exception as error:  # Email outages must not affect printer collection.
        notification.email_status = Notification.EmailStatus.FAILED
        notification.email_error = type(error).__name__[:300]
        notification.save(update_fields=("email_status", "email_error"))
        logger.warning(
            "Falha ao enviar notificação por e-mail (%s).", type(error).__name__
        )
        return False

    notification.email_status = Notification.EmailStatus.SENT
    notification.save(update_fields=("email_status",))
    return True
