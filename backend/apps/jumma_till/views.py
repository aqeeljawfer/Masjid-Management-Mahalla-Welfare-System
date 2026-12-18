from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status, viewsets
from rest_framework.response import Response

from apps.accounts.permissions import IsTreasurerOrAdmin
from apps.jumma_till.models import JummaTillCount
from apps.jumma_till.serializers import JummaTillCountSerializer
from apps.jumma_till.services import record_jumma_till_count
from apps.ops.services import get_client_ip


class JummaTillCountViewSet(viewsets.ModelViewSet):
    permission_classes = [IsTreasurerOrAdmin]
    serializer_class = JummaTillCountSerializer
    filterset_fields = ["collection_date"]
    search_fields = ["count_no", "counter_name", "verifier_name"]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        return (
            JummaTillCount.objects.alive()
            .select_related("fund_transaction", "recorded_by")
            .order_by("-collection_date", "-id")
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            till = record_jumma_till_count(
                collection_date=serializer.validated_data["collection_date"],
                note_counts=serializer.validated_data.get("note_counts", {}),
                coin_counts=serializer.validated_data.get("coin_counts", {}),
                counter_name=serializer.validated_data["counter_name"],
                verifier_name=serializer.validated_data["verifier_name"],
                notes=serializer.validated_data.get("notes", ""),
                actor=request.user,
                ip_address=get_client_ip(request),
            )
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(JummaTillCountSerializer(till).data, status=status.HTTP_201_CREATED)
