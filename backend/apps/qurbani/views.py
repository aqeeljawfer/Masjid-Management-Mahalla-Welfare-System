from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsClerkOrAbove, IsSuperAdmin
from apps.ops.services import get_client_ip
from apps.qurbani.models import QurbaniAllocation, QurbaniCampaign, QurbaniDonorAnimal
from apps.qurbani.serializers import (
    QurbaniAllocationSerializer,
    QurbaniCampaignSerializer,
    QurbaniDonorAnimalSerializer,
)
from apps.qurbani.services import (
    claim_qurbani_parcel,
    lock_campaign_allocations,
    preview_stock_reconciliation,
)


class QurbaniCampaignViewSet(viewsets.ModelViewSet):
    serializer_class = QurbaniCampaignSerializer
    filterset_fields = ["year", "status"]
    search_fields = ["name"]

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy", "lock"):
            return [IsSuperAdmin()]
        return [IsClerkOrAbove()]

    def get_queryset(self):
        return (
            QurbaniCampaign.objects.alive()
            .select_related("locked_by")
            .annotate(
                donor_count=Count("donors", filter=Q(donors__is_deleted=False), distinct=True),
                allocation_count=Count("allocations", distinct=True),
                claimed_count=Count("allocations", filter=Q(allocations__is_claimed=True), distinct=True),
            )
            .order_by("-year", "-id")
        )

    @action(detail=True, methods=["get"], url_path="reconciliation-preview")
    def reconciliation_preview(self, request, pk=None):
        campaign = self.get_object()
        return Response(preview_stock_reconciliation(campaign))

    @action(detail=True, methods=["post"], permission_classes=[IsSuperAdmin], url_path="lock")
    def lock(self, request, pk=None):
        campaign = self.get_object()
        allow_deficit = bool(request.data.get("allow_deficit", False))
        try:
            result = lock_campaign_allocations(
                campaign=campaign,
                actor=request.user,
                allow_deficit=allow_deficit,
                ip_address=get_client_ip(request),
            )
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(result, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], permission_classes=[IsClerkOrAbove], url_path="claim")
    def claim(self, request, pk=None):
        campaign = self.get_object()
        qr_payload = str(request.data.get("qr_payload", "")).strip()
        if not qr_payload:
            return Response({"detail": "qr_payload is required."}, status=status.HTTP_400_BAD_REQUEST)
        idempotency_key = str(request.data.get("idempotency_key", "")).strip()
        try:
            payload, newly_claimed = claim_qurbani_parcel(
                campaign=campaign,
                qr_payload=qr_payload,
                actor=request.user,
                idempotency_key=idempotency_key,
                ip_address=get_client_ip(request),
            )
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        http_code = status.HTTP_200_OK if newly_claimed else status.HTTP_409_CONFLICT
        return Response(payload, status=http_code)


class QurbaniDonorAnimalViewSet(viewsets.ModelViewSet):
    permission_classes = [IsClerkOrAbove]
    serializer_class = QurbaniDonorAnimalSerializer
    filterset_fields = ["campaign", "animal_type", "share_type"]
    search_fields = ["tag_number", "donor_name", "donor_phone", "behalf_of_names"]

    def get_queryset(self):
        return QurbaniDonorAnimal.objects.alive().select_related("campaign", "household").order_by("tag_number")

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.soft_delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class QurbaniAllocationViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsClerkOrAbove]
    serializer_class = QurbaniAllocationSerializer
    filterset_fields = ["campaign", "is_claimed", "zakat_bonus_applied"]
    search_fields = ["household__household_id", "household__head_name", "household__street_zone"]

    def get_queryset(self):
        return (
            QurbaniAllocation.objects.select_related("household", "claimed_by")
            .order_by("household__household_id")
        )
