from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsTreasurerOrAdmin
from apps.accounting.models import ExpenseVoucher, Fund, FundTransaction
from apps.accounting.serializers import (
    CreateDonationSerializer,
    ExpenseVoucherSerializer,
    FundSerializer,
    FundTransactionSerializer,
    ReverseTransactionSerializer,
)
from apps.accounting.services import (
    calculate_fund_balance,
    get_fund_by_code,
    get_monthly_balance_sheet,
    record_expense,
    record_fund_transaction,
    reject_cross_fund_transfer,
    reverse_fund_transaction,
)
from apps.ops.services import get_client_ip
from apps.ops.utils import colombo_today


class FundViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsTreasurerOrAdmin]
    serializer_class = FundSerializer
    pagination_class = None

    def get_queryset(self):
        return Fund.objects.alive().order_by("code")

    def list(self, request, *args, **kwargs):
        data = []
        for fund in self.get_queryset():
            bal = calculate_fund_balance(fund)
            data.append(
                {
                    "id": fund.id,
                    "code": fund.code,
                    "name": fund.name,
                    "description": fund.description,
                    "is_active": fund.is_active,
                    "total_credits": str(bal["total_credits"]),
                    "total_debits": str(bal["total_debits"]),
                    "balance": str(bal["balance"]),
                }
            )
        return Response(data)


class FundTransactionViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsTreasurerOrAdmin]
    serializer_class = FundTransactionSerializer
    filterset_fields = ["fund", "fund__code", "entry_type", "source_module", "transaction_date"]
    search_fields = ["tx_no", "reference_no", "description", "category"]
    ordering_fields = ["transaction_date", "amount", "id"]

    def get_queryset(self):
        return (
            FundTransaction.objects.select_related("fund", "created_by", "reversal_entry")
            .order_by("-transaction_date", "-id")
        )

    @action(detail=False, methods=["post"], url_path="record-donation")
    def record_donation(self, request):
        serializer = CreateDonationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            fund = get_fund_by_code(serializer.validated_data["fund_code"])
            tx = record_fund_transaction(
                fund=fund,
                entry_type=FundTransaction.EntryType.CREDIT,
                amount=serializer.validated_data["amount"],
                source_module=FundTransaction.SourceModule.DONATION,
                description=serializer.validated_data["description"],
                created_by=request.user,
                transaction_date=serializer.validated_data.get("transaction_date"),
                reference_no=serializer.validated_data.get("reference_no", ""),
                category=serializer.validated_data.get("category", "DONATION"),
                ip_address=get_client_ip(request),
            )
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(FundTransactionSerializer(tx).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="reverse")
    def reverse(self, request, pk=None):
        tx = self.get_object()
        serializer = ReverseTransactionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            rev = reverse_fund_transaction(
                original=tx,
                reason=serializer.validated_data["reason"],
                actor=request.user,
                ip_address=get_client_ip(request),
            )
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(FundTransactionSerializer(rev).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"], url_path="transfer")
    def transfer_forbidden(self, request):
        try:
            reject_cross_fund_transfer()
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)


class ExpenseVoucherViewSet(viewsets.ModelViewSet):
    permission_classes = [IsTreasurerOrAdmin]
    serializer_class = ExpenseVoucherSerializer
    filterset_fields = ["fund", "fund__code", "category", "expense_date"]
    search_fields = ["voucher_no", "payee", "description", "category"]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        return (
            ExpenseVoucher.objects.alive()
            .select_related("fund", "transaction", "recorded_by")
            .order_by("-expense_date", "-id")
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            voucher = record_expense(
                fund=serializer.validated_data["fund"],
                payee=serializer.validated_data["payee"],
                category=serializer.validated_data["category"],
                amount=serializer.validated_data["amount"],
                expense_date=serializer.validated_data.get("expense_date"),
                description=serializer.validated_data["description"],
                actor=request.user,
                ip_address=get_client_ip(request),
            )
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(ExpenseVoucherSerializer(voucher).data, status=status.HTTP_201_CREATED)


class MonthlyBalanceSheetView(APIView):
    permission_classes = [IsTreasurerOrAdmin]

    def get(self, request):
        today = colombo_today()
        year = int(request.query_params.get("year", today.year))
        month = int(request.query_params.get("month", today.month))
        if month < 1 or month > 12:
            return Response({"detail": "Month must be between 1 and 12."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(get_monthly_balance_sheet(year, month))
