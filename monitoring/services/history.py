import math
from decimal import Decimal, InvalidOperation

from django.utils import timezone

from monitoring.models import PrinterStateHistory, PrintJobHistory, TemperatureHistory


def save_temperature_history(temperature_data):
    # OctoPrint's printer API names the first extruder "tool0".
    tool = temperature_data.get("tool") or temperature_data.get("tool0") or {}
    bed = temperature_data.get("bed") or {}

    if not all(key in tool for key in ("actual", "target")):
        return None

    if not all(key in bed for key in ("actual", "target")):
        return None

    values = (tool["actual"], tool["target"], bed["actual"], bed["target"])
    try:
        if not all(math.isfinite(float(value)) for value in values):
            return None
    except TypeError, ValueError:
        return None

    return TemperatureHistory.objects.create(
        nozzle_actual=tool["actual"],
        nozzle_target=tool["target"],
        bed_actual=bed["actual"],
        bed_target=bed["target"],
    )


def save_printer_state_history(state_data):
    state = state_data.get("state")
    flags = state_data.get("flags") or {}

    if not state:
        return None

    return PrinterStateHistory.objects.create(
        state=state,
        flags=flags,
    )


def save_print_job_history(job_data):
    file_name = job_data.get("file")
    state = job_data.get("state")
    progress = job_data.get("progress")
    if not state:
        return None

    active_states = {"Printing", "Paused"}
    if progress is not None:
        try:
            progress = Decimal(str(progress))
        except InvalidOperation, TypeError, ValueError:
            return None
        if not progress.is_finite() or not 0 <= progress <= 100:
            return None

    active_job = (
        PrintJobHistory.objects.filter(completed_at__isnull=True)
        .filter(state__in=active_states)
        .order_by("-created_at")
        .first()
    )

    if not file_name:
        if active_job and state not in active_states:
            active_job.state = state
            if progress is not None:
                active_job.progress = progress
            if job_data.get("print_time") is not None:
                active_job.print_time = job_data["print_time"]
            if job_data.get("print_time_left") is not None:
                active_job.print_time_left = job_data["print_time_left"]
            if state == "Operational" and progress is not None and progress >= 100:
                active_job.completed_at = timezone.now()
            active_job.save()
            return active_job
        return None

    current_job = (
        active_job if active_job and active_job.file_name == file_name else None
    )

    if current_job is None and state in active_states:
        return PrintJobHistory.objects.create(
            file_name=file_name,
            state=state,
            progress=progress or 0,
            print_time=job_data.get("print_time"),
            print_time_left=job_data.get("print_time_left"),
            started_at=timezone.now(),
        )

    terminal_states = {"Completed", "Cancelled", "Canceled", "Failed", "Error"}
    if (
        current_job is None
        and file_name
        and (state in terminal_states or (progress is not None and progress >= 100))
    ):
        previous = PrintJobHistory.objects.filter(file_name=file_name).first()
        if previous and (
            previous.state == state
            or (progress is not None and previous.progress >= 100)
        ):
            return previous
        return PrintJobHistory.objects.create(
            file_name=file_name,
            state=state,
            progress=progress or 0,
            print_time=job_data.get("print_time"),
            print_time_left=job_data.get("print_time_left"),
            completed_at=(
                timezone.now()
                if state == "Completed"
                or (state == "Operational" and progress is not None and progress >= 100)
                else None
            ),
        )

    if current_job is None:
        return None

    current_job.state = state
    if progress is not None:
        current_job.progress = progress
    if job_data.get("print_time") is not None:
        current_job.print_time = job_data["print_time"]
    if job_data.get("print_time_left") is not None:
        current_job.print_time_left = job_data["print_time_left"]

    # OctoPrint's current-job API exposes progress, not reliable terminal
    # outcomes for cancellation or disconnection. Only 100% confirms success.
    if state == "Completed" or (
        state == "Operational" and progress is not None and progress >= 100
    ):
        current_job.completed_at = timezone.now()

    current_job.save()
    return current_job
