from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.sandha.views import (
    SandhaArrearsDefaultersView,
    SandhaAssessmentViewSet,
    SandhaPaymentViewSet,
    SandhaSettingsView,
    SendSandhaRemindersView,
)

router = DefaultRouter()
router.register("assessments", SandhaAssessmentViewSet, basename="sandha-assessments")
router.register("payments", SandhaPaymentViewSet, basename="sandha-payments")

urlpatterns = [
    path("settings/", SandhaSettingsView.as_view(), name="sandha-settings"),
    path("defaulters/", SandhaArrearsDefaultersView.as_view(), name="sandha-defaulters"),
    path("send-reminders/", SendSandhaRemindersView.as_view(), name="sandha-send-reminders"),
    path("", include(router.urls)),
]
