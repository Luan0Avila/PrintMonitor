from monitoring.services.events import (
    record_communication_failure,
    record_connection_observation,
    record_job_transition,
)
from monitoring.services.history import (
    save_print_job_history,
    save_printer_state_history,
    save_temperature_history,
)
from printer.services.octoprint import OctoPrintClient, OctoPrintError


def collect_printer_data():
    client = OctoPrintClient()
    try:
        dashboard_data = client.get_dashboard_data()
    except OctoPrintError:
        record_communication_failure()
        raise

    connection = dashboard_data.get("connection") or {}
    printer_data = dashboard_data.get("printer") or {}
    record_connection_observation(connection.get("connected", False), printer_data)

    if not connection.get("connected"):
        return dashboard_data

    record_job_transition(dashboard_data.get("job"))
    temperature_data = dashboard_data.get("temperature") or {}
    job_data = dashboard_data.get("job") or {}

    save_temperature_history(temperature_data)

    save_printer_state_history(
        {
            "state": printer_data.get("state"),
            "flags": printer_data.get("flags"),
        }
    )

    if job_data:
        save_print_job_history(job_data)

    return dashboard_data
