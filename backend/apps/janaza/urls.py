from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.janaza.views import JanazaRecordViewSet

router = DefaultRouter()
router.register("", JanazaRecordViewSet, basename="janaza")

urlpatterns = [
    path("", include(router.urls)),
]
