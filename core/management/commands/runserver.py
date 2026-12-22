import logging
import subprocess
import sys

from django.conf import settings
from django.contrib.staticfiles.management.commands.runserver import (
    Command as StaticFilesRunserverCommand,
)

logger = logging.getLogger(__name__)


class Command(StaticFilesRunserverCommand):
    """Run the periodic collector for as long as Django's development server runs."""

    def inner_run(self, *args, **options):
        command = [
            sys.executable,
            str(settings.BASE_DIR / "manage.py"),
            "run_monitoring_collector",
        ]
        try:
            collector = subprocess.Popen(command, cwd=settings.BASE_DIR)
        except OSError as error:
            logger.error(
                "Não foi possível iniciar o coletor periódico (%s).",
                type(error).__name__,
            )
            return super().inner_run(*args, **options)

        try:
            return super().inner_run(*args, **options)
        finally:
            if collector.poll() is None:
                collector.terminate()
                try:
                    collector.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    collector.kill()
                    collector.wait()
