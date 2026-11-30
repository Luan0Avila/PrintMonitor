from django.urls import path

from monitoring.views import (
    CameraAvailabilityView,
    LatestPrinterStatusView,
    LatestTemperatureView,
    MarkAllNotificationsReadView,
    MarkNotificationReadView,
    NotificationDetailView,
    NotificationListView,
    PrinterStateHistoryListView,
    PrintJobDetailView,
    PrintJobHistoryListView,
    TemperatureHistoryListView,
    UnreadNotificationCountView,
)

urlpatterns = [
    path("status/", LatestPrinterStatusView.as_view(), name="monitoring-status"),
    path(
        "temperature/", LatestTemperatureView.as_view(), name="monitoring-temperature"
    ),
    path(
        "temperature/history/",
        TemperatureHistoryListView.as_view(),
        name="temperature-history",
    ),
    path(
        "states/", PrinterStateHistoryListView.as_view(), name="printer-state-history"
    ),
    path("jobs/", PrintJobHistoryListView.as_view(), name="print-job-history"),
    path("jobs/<int:id>/", PrintJobDetailView.as_view(), name="print-job-detail"),
    path("notifications/", NotificationListView.as_view(), name="notification-list"),
    path(
        "notifications/unread-count/",
        UnreadNotificationCountView.as_view(),
        name="notification-unread-count",
    ),
    path(
        "notifications/read-all/",
        MarkAllNotificationsReadView.as_view(),
        name="notification-read-all",
    ),
    path(
        "notifications/camera/",
        CameraAvailabilityView.as_view(),
        name="notification-camera",
    ),
    path(
        "notifications/<int:pk>/read/",
        MarkNotificationReadView.as_view(),
        name="notification-read",
    ),
    path(
        "notifications/<int:pk>/",
        NotificationDetailView.as_view(),
        name="notification-detail",
    ),
]
