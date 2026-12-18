from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsClerkOrAbove, IsSuperAdmin
from apps.sms_center.models import SmsBatch, SmsOutbox
from apps.sms_center.serializers import SmsBatchSerializer, SmsOutboxSerializer
from apps.sms_center.services import dispatch_single_sms, enqueue_sms, process_pending_outbox


class SmsBatchViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsClerkOrAbove]
    serializer_class = SmsBatchSerializer
    filterset_fields = ["category", "provider", "language"]
    search_fields = ["batch_no", "title"]

    def get_queryset(self):
        return SmsBatch.objects.alive().select_related("created_by").order_by("-created_at", "-id")


class SmsOutboxViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsClerkOrAbove]
    serializer_class = SmsOutboxSerializer
    filterset_fields = ["status", "provider", "language", "batch", "reference_type"]
    search_fields = ["recipient_phone", "recipient_name", "message"]

    def get_queryset(self):
        return SmsOutbox.objects.alive().select_related("batch").order_by("-created_at", "-id")

    @action(detail=True, methods=["post"], permission_classes=[IsSuperAdmin], url_path="retry")
    def retry(self, request, pk=None):
        row = self.get_object()
        row.status = SmsOutbox.Status.PENDING
        row.save(update_fields=["status", "updated_at"])
        updated = dispatch_single_sms(row)
        return Response(SmsOutboxSerializer(updated).data)


class QueueSingleSmsView(APIView):
    permission_classes = [IsClerkOrAbove]

    def post(self, request):
        phone = str(request.data.get("recipient_phone", "")).strip()
        message = str(request.data.get("message", "")).strip()
        if not phone or not message:
            return Response(
                {"detail": "recipient_phone and message are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        row = enqueue_sms(
            recipient_phone=phone,
            message=message,
            recipient_name=str(request.data.get("recipient_name", "")),
            language=str(request.data.get("language", "EN")),
            provider=request.data.get("provider"),
            reference_type="MANUAL",
        )
        return Response(SmsOutboxSerializer(row).data, status=status.HTTP_201_CREATED)


class ProcessSmsOutboxView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request):
        summary = process_pending_outbox(limit=int(request.data.get("limit", 100)))
        return Response(summary)
