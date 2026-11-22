from contextlib import nullcontext
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from monitoring.management.commands.run_monitoring_collector import (
    collector_process_lock,
)
from printer.services.octoprint import OctoPrintTimeoutError


@pytest.fixture
def connected_dashboard_data():
    return {
        "connection": {"connected": True},
        "printer": {"state": "Operational"},
    }


def test_periodic_collector_runs_and_uses_configured_interval(
    connected_dashboard_data,
):
    with (
        override_settings(MONITORING_INTERVAL=7),
        patch(
            "monitoring.management.commands.run_monitoring_collector.collector_process_lock",
            return_value=nullcontext(),
        ),
        patch(
            "monitoring.management.commands.run_monitoring_collector.collect_printer_data",
            return_value=connected_dashboard_data,
        ) as collector,
        patch(
            "monitoring.management.commands.run_monitoring_collector.time.monotonic",
            side_effect=[100, 101],
        ),
        patch(
            "monitoring.management.commands.run_monitoring_collector.time.sleep",
            side_effect=KeyboardInterrupt,
        ) as sleep,
    ):
        with pytest.raises(KeyboardInterrupt):
            call_command("run_monitoring_collector")

    collector.assert_called_once_with()
    sleep.assert_called_once_with(6)


def test_periodic_collector_recovers_after_communication_failure(
    connected_dashboard_data,
):
    with (
        override_settings(MONITORING_INTERVAL=7),
        patch(
            "monitoring.management.commands.run_monitoring_collector.collector_process_lock",
            return_value=nullcontext(),
        ),
        patch(
            "monitoring.management.commands.run_monitoring_collector.collect_printer_data",
            side_effect=[
                OctoPrintTimeoutError("timeout"),
                connected_dashboard_data,
            ],
        ) as collector,
        patch(
            "monitoring.management.commands.run_monitoring_collector.time.monotonic",
            side_effect=[100, 101, 108],
        ),
        patch(
            "monitoring.management.commands.run_monitoring_collector.time.sleep",
            side_effect=[None, KeyboardInterrupt],
        ) as sleep,
    ):
        with pytest.raises(KeyboardInterrupt):
            call_command("run_monitoring_collector")

    assert collector.call_count == 2
    assert [call.args[0] for call in sleep.call_args_list] == [6, 6]


def test_periodic_collector_continues_after_unexpected_exception(
    connected_dashboard_data,
):
    with (
        override_settings(MONITORING_INTERVAL=1),
        patch(
            "monitoring.management.commands.run_monitoring_collector.collector_process_lock",
            return_value=nullcontext(),
        ),
        patch(
            "monitoring.management.commands.run_monitoring_collector.collect_printer_data",
            side_effect=[RuntimeError("unexpected"), connected_dashboard_data],
        ) as collector,
        patch(
            "monitoring.management.commands.run_monitoring_collector.time.monotonic",
            side_effect=[10, 10.1, 11.1],
        ),
        patch(
            "monitoring.management.commands.run_monitoring_collector.time.sleep",
            side_effect=[None, KeyboardInterrupt],
        ),
    ):
        with pytest.raises(KeyboardInterrupt):
            call_command("run_monitoring_collector")

    assert collector.call_count == 2


def test_process_lock_prevents_second_collector_instance(tmp_path):
    with override_settings(BASE_DIR=tmp_path):
        with collector_process_lock():
            with pytest.raises(CommandError, match="Já existe uma instância"):
                with collector_process_lock():
                    pass


def test_default_monitoring_interval_is_thirty_seconds(settings):
    assert settings.MONITORING_INTERVAL == 30
