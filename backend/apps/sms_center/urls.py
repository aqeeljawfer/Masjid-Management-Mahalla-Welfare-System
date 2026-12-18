from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.sms_center.views import (
    ProcessSmsOutboxView,
    QueueSingleSmsView,
    SmsBatchViewSet,
    SmsOutboxViewSet,
)

router = DefaultRouter()
router.register("batches", SmsBatchViewSet, basename="sms-batches")
router.register("outbox", SmsOutboxViewSet, basename="sms-outbox")

urlpatterns = [
    path("send/", QueueSingleSmsView.as_view(), name="sms-send"),
    path("process/", ProcessSmsOutboxView.as_view(), name="sms-process"),
    path("", include(router.urls)),
]
