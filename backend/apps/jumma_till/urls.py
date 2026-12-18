from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.jumma_till.views import JummaTillCountViewSet

router = DefaultRouter()
router.register("", JummaTillCountViewSet, basename="jumma-till")

urlpatterns = [
    path("", include(router.urls)),
]
