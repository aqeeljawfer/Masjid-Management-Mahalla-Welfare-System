from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsClerkOrAbove, IsTreasurerOrAdmin
from apps.households.models import Household
from apps.ops.services import get_client_ip
from apps.sandha.models import SandhaAssessment, SandhaPayment
from apps.sandha.serializers import (
    RecordSandhaPaymentSerializer,
    SandhaAssessmentSerializer,
    SandhaPaymentSerializer,
)
from apps.sandha.services import (
    build_thermal_receipt_payload,
    get_arrears_defaulters,
    get_arrears_threshold_months,
    get_standard_sandha_fee,
    record_sandha_payment,
    run_monthly_arrears_job,
    send_trilingual_arrears_reminders,
    update_standard_sandha_fee,
)


class SandhaSettingsView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsClerkOrAbove()]
        return [IsTreasurerOrAdmin()]

    def get(self, request):
        return Response(
            {
                "standard_fee_lkr": str(get_standard_sandha_fee()),
                "arrears_threshold_months": get_arrears_threshold_months(),
            }
        )

    def post(self, request):
        try:
            fee = Decimal(str(request.data.get("standard_fee_lkr", "")))
            threshold_raw = request.data.get("arrears_threshold_months")
            threshold = int(threshold_raw) if threshold_raw is not None else None
            data = update_standard_sandha_fee(new_fee=fee, threshold_months=threshold, actor=request.user)
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(data)


class SandhaAssessmentViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsClerkOrAbove]
    serializer_class = SandhaAssessmentSerializer
    filterset_fields = ["household", "year", "month", "status"]
    search_fields = ["household__household_id", "household__head_name", "household__street_zone"]

    def get_queryset(self):
        return (
            SandhaAssessment.objects.alive()
            .select_related("household")
            .order_by("-year", "-month", "household__household_id")
        )

    @action(detail=False, methods=["post"], permission_classes=[IsTreasurerOrAdmin], url_path="run-monthly-job")
    def run_job(self, request):
        year = request.data.get("year")
        month = request.data.get("month")
        result = run_monthly_arrears_job(
            year=int(year) if year else None,
            month=int(month) if month else None,
            actor=request.user,
        )
        return Response(result, status=status.HTTP_200_OK)


class SandhaPaymentViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsClerkOrAbove]
    serializer_class = SandhaPaymentSerializer
    filterset_fields = ["household", "payment_type", "payment_method", "payment_date"]
    search_fields = ["receipt_no", "household__household_id", "household__head_name"]

    def get_queryset(self):
        return (
            SandhaPayment.objects.alive()
            .select_related("household", "fund_transaction", "collected_by")
            .order_by("-payment_date", "-id")
        )

    def create(self, request, *args, **kwargs):
        serializer = RecordSandhaPaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        hh = Household.objects.alive().filter(pk=serializer.validated_data["household"]).first()
        if not hh:
            return Response({"detail": "Household not found."}, status=status.HTTP_404_NOT_FOUND)
        try:
            payment = record_sandha_payment(
                household=hh,
                payment_type=serializer.validated_data["payment_type"],
                payment_method=serializer.validated_data["payment_method"],
                periods=serializer.validated_data["periods"],
                actor=request.user,
                notes=serializer.validated_data.get("notes", ""),
                payment_date=serializer.validated_data.get("payment_date"),
                ip_address=get_client_ip(request),
            )
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(SandhaPaymentSerializer(payment).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="thermal-receipt")
    def thermal_receipt(self, request, pk=None):
        payment = self.get_object()
        return Response(build_thermal_receipt_payload(payment))


class SandhaArrearsDefaultersView(APIView):
    permission_classes = [IsClerkOrAbove]

    def get(self, request):
        min_months_raw = request.query_params.get("min_months")
        min_months = int(min_months_raw) if min_months_raw else None
        return Response(
            {
                "threshold_months": min_months if min_months is not None else get_arrears_threshold_months(),
                "defaulters": get_arrears_defaulters(min_months=min_months),
            }
        )


class SendSandhaRemindersView(APIView):
    permission_classes = [IsTreasurerOrAdmin]

    def post(self, request):
        min_months_raw = request.data.get("min_months")
        min_months = int(min_months_raw) if min_months_raw else None
        batch = send_trilingual_arrears_reminders(min_months=min_months, actor=request.user)
        return Response(
            {
                "batch_no": batch.batch_no,
                "total_queued": batch.total_count,
                "category": batch.category,
            },
            status=status.HTTP_201_CREATED,
        )
