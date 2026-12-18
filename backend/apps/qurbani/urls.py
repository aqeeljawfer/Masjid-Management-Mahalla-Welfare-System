from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.qurbani.views import (
    QurbaniAllocationViewSet,
    QurbaniCampaignViewSet,
    QurbaniDonorAnimalViewSet,
)

router = DefaultRouter()
router.register("campaigns", QurbaniCampaignViewSet, basename="qurbani-campaigns")
router.register("donors", QurbaniDonorAnimalViewSet, basename="qurbani-donors")
router.register("allocations", QurbaniAllocationViewSet, basename="qurbani-allocations")

urlpatterns = [
    path("", include(router.urls)),
]
