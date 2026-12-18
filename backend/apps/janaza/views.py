from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsClerkOrAbove
from apps.janaza.models import JanazaRecord
from apps.janaza.serializers import JanazaRecordSerializer
from apps.janaza.services import broadcast_janaza_sms, record_janaza
from apps.ops.services import get_client_ip


class JanazaRecordViewSet(viewsets.ModelViewSet):
    permission_classes = [IsClerkOrAbove]
    serializer_class = JanazaRecordSerializer
    filterset_fields = ["household", "date_of_death", "burial_ground"]
    search_fields = ["case_no", "member__full_name", "member__nic", "household__household_id", "burial_plot_no"]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        return (
            JanazaRecord.objects.alive()
            .select_related("member", "household", "welfare_transaction", "sms_batch", "recorded_by")
            .order_by("-date_of_death", "-id")
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        member = serializer.validated_data.pop("member")
        try:
            record = record_janaza(
                member=member,
                data=dict(serializer.validated_data),
                actor=request.user,
                ip_address=get_client_ip(request),
            )
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(JanazaRecordSerializer(record).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="broadcast-sms")
    def broadcast_sms(self, request, pk=None):
        record = self.get_object()
        batch = broadcast_janaza_sms(
            record=record,
            actor=request.user,
            ip_address=get_client_ip(request),
        )
        return Response(
            {
                "case_no": record.case_no,
                "batch_no": batch.batch_no,
                "total_queued": batch.total_count,
                "provider": batch.provider,
            },
            status=status.HTTP_201_CREATED,
        )
