from datetime import datetime, time

from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from monitoring.models import (
    Notification,
    PrinterStateHistory,
    PrintJobHistory,
    TemperatureHistory,
)
from monitoring.pagination import MonitoringPagination
from monitoring.serializers import (
    NotificationSerializer,
    PrinterStateHistorySerializer,
    PrintJobHistorySerializer,
    TemperatureHistorySerializer,
)
from monitoring.services.events import (
    mark_all_notifications_read,
    mark_notification_read,
    record_camera_availability,
)


class LatestRecordView(APIView):
    model = None
    serializer_class = None
    timestamp_field = "recorded_at"

    def get(self, request):
        record = self.model.objects.order_by(f"-{self.timestamp_field}").first()
        data = self.serializer_class(record).data if record else None
        return Response({"data": data})


class LatestPrinterStatusView(LatestRecordView):
    model = PrinterStateHistory
    serializer_class = PrinterStateHistorySerializer


class LatestTemperatureView(LatestRecordView):
    model = TemperatureHistory
    serializer_class = TemperatureHistorySerializer


class DateFilteredListView(generics.ListAPIView):
    pagination_class = MonitoringPagination
    date_field = "recorded_at"

    def _date_bound(self, value, param, end_of_day=False):
        if value is None:
            return None
        try:
            parsed = parse_date(value)
        except ValueError:
            parsed = None
        if parsed is None:
            raise ValidationError(
                {param: "Informe uma data válida no formato YYYY-MM-DD."}
            )
        bound_time = time.max if end_of_day else time.min
        bound = datetime.combine(parsed, bound_time)
        if timezone.is_aware(timezone.now()):
            bound = timezone.make_aware(bound, timezone.get_current_timezone())
        return bound

    def get_queryset(self):
        queryset = self.model.objects.all().order_by(f"-{self.date_field}")
        start = self._date_bound(
            self.request.query_params.get("start_date"), "start_date"
        )
        end = self._date_bound(
            self.request.query_params.get("end_date"), "end_date", end_of_day=True
        )
        if start and end and start > end:
            raise ValidationError(
                {"end_date": "A data final deve ser igual ou posterior à data inicial."}
            )
        if start:
            queryset = queryset.filter(**{f"{self.date_field}__gte": start})
        if end:
            queryset = queryset.filter(**{f"{self.date_field}__lte": end})
        return queryset


class TemperatureHistoryListView(DateFilteredListView):
    model = TemperatureHistory
    serializer_class = TemperatureHistorySerializer


class PrinterStateHistoryListView(DateFilteredListView):
    model = PrinterStateHistory
    serializer_class = PrinterStateHistorySerializer


class PrintJobHistoryListView(DateFilteredListView):
    model = PrintJobHistory
    serializer_class = PrintJobHistorySerializer
    date_field = "created_at"


class PrintJobDetailView(generics.RetrieveAPIView):
    queryset = PrintJobHistory.objects.all()
    serializer_class = PrintJobHistorySerializer
    lookup_url_kwarg = "id"


class NotificationListView(generics.ListAPIView):
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer
    pagination_class = MonitoringPagination


class NotificationDetailView(generics.RetrieveAPIView):
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer


class UnreadNotificationCountView(APIView):
    def get(self, request):
        return Response(
            {"count": Notification.objects.filter(read_at__isnull=True).count()}
        )


@method_decorator(csrf_protect, name="dispatch")
class MarkNotificationReadView(APIView):
    def post(self, request, pk):
        try:
            notification = Notification.objects.get(pk=pk)
        except Notification.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)
        mark_notification_read(notification)
        return Response(NotificationSerializer(notification).data)


@method_decorator(csrf_protect, name="dispatch")
class MarkAllNotificationsReadView(APIView):
    def post(self, request):
        return Response({"updated": mark_all_notifications_read()})


@method_decorator(csrf_protect, name="dispatch")
class CameraAvailabilityView(APIView):
    permission_classes = (AllowAny,)

    def post(self, request):
        available = request.data.get("available")
        if not isinstance(available, bool):
            raise ValidationError({"available": "Informe um valor booleano."})
        record_camera_availability(available)
        return Response(status=status.HTTP_204_NO_CONTENT)
