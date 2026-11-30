from rest_framework import serializers

from monitoring.models import (
    Notification,
    PrinterStateHistory,
    PrintJobHistory,
    TemperatureHistory,
)


class NotificationSerializer(serializers.ModelSerializer):
    is_read = serializers.SerializerMethodField()
    is_resolved = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = (
            "id",
            "title",
            "description",
            "event_type",
            "severity",
            "created_at",
            "read_at",
            "resolved_at",
            "is_read",
            "is_resolved",
        )

    def get_is_read(self, obj):
        return obj.read_at is not None

    def get_is_resolved(self, obj):
        return obj.resolved_at is not None


class TemperatureHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = TemperatureHistory
        fields = (
            "id",
            "nozzle_actual",
            "nozzle_target",
            "bed_actual",
            "bed_target",
            "recorded_at",
        )


class PrinterStateHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = PrinterStateHistory
        fields = ("id", "state", "flags", "recorded_at")


class PrintJobHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = PrintJobHistory
        fields = (
            "id",
            "file_name",
            "state",
            "progress",
            "print_time",
            "print_time_left",
            "started_at",
            "completed_at",
            "created_at",
            "updated_at",
        )
