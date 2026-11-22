import fcntl
import logging
import time
from contextlib import contextmanager

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from monitoring.services.collector import collect_printer_data

logger = logging.getLogger(__name__)


@contextmanager
def collector_process_lock():
    lock_path = settings.BASE_DIR / "logs" / "monitoring-collector.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)

    with lock_path.open("a+") as lock_file:
        try:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise CommandError(
                "Já existe uma instância do coletor em execução."
            ) from error

        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


class Command(BaseCommand):
    help = "Executa a coleta periódica dos dados da impressora via OctoPrint."

    def handle(self, *args, **options):
        interval = settings.MONITORING_INTERVAL
        with collector_process_lock():
            logger.info(
                "Coletor periódico iniciado; intervalo configurado: %s segundos.",
                interval,
            )
            next_run = time.monotonic()

            while True:
                try:
                    data = collect_printer_data()
                except Exception:
                    logger.exception("Falha durante a coleta; o processo continuará.")
                else:
                    connection = data.get("connection") or {}
                    if connection.get("connected"):
                        printer = data.get("printer") or {}
                        logger.info(
                            "Coleta concluída; estado da impressora: %s.",
                            printer.get("state", "desconhecido"),
                        )
                    else:
                        logger.warning(
                            "OctoPrint respondeu, mas a impressora está desconectada."
                        )

                next_run += interval
                now = time.monotonic()
                if next_run <= now:
                    missed_intervals = int((now - next_run) // interval) + 1
                    next_run += missed_intervals * interval
                time.sleep(max(0, next_run - now))
