from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.households.views import (
    CertificateVerifyView,
    CertificateViewSet,
    HouseholdViewSet,
    MemberViewSet,
)

router = DefaultRouter()
router.register("members", MemberViewSet, basename="members")
router.register("certificates", CertificateViewSet, basename="certificates")
router.register("", HouseholdViewSet, basename="households")

urlpatterns = [
    path("certificates/verify/<str:certificate_no>/", CertificateVerifyView.as_view(), name="certificate-verify"),
    path("", include(router.urls)),
]
