from django.core.management.base import BaseCommand

from monitoring.models import Notification
from monitoring.services.email import send_notification_email


class Command(BaseCommand):
    help = "Envia notificações pendentes por e-mail, fora do processo de coleta."

    def add_arguments(self, parser):
        parser.add_argument(
            "--retry-failed",
            action="store_true",
            help="Tenta novamente envios que falharam anteriormente.",
        )

    def handle(self, *args, **options):
        statuses = [Notification.EmailStatus.PENDING]
        if options["retry_failed"]:
            statuses.append(Notification.EmailStatus.FAILED)
        sent = 0
        for notification in Notification.objects.filter(email_status__in=statuses):
            if send_notification_email(
                notification, retry_failed=options["retry_failed"]
            ):
                sent += 1
        self.stdout.write(self.style.SUCCESS(f"E-mails enviados: {sent}."))
