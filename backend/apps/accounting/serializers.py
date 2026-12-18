from rest_framework import serializers

from apps.accounting.models import ExpenseVoucher, Fund, FundTransaction


class FundSerializer(serializers.ModelSerializer):
    total_credits = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    total_debits = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    balance = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = Fund
        fields = [
            "id",
            "code",
            "name",
            "description",
            "is_active",
            "total_credits",
            "total_debits",
            "balance",
        ]


class FundTransactionSerializer(serializers.ModelSerializer):
    fund_code = serializers.CharField(source="fund.code", read_only=True)
    fund_name = serializers.CharField(source="fund.name", read_only=True)
    created_by_name = serializers.CharField(source="created_by.username", read_only=True)
    is_reversed = serializers.SerializerMethodField()
    reversal_tx_no = serializers.SerializerMethodField()

    class Meta:
        model = FundTransaction
        fields = [
            "id",
            "tx_no",
            "fund",
            "fund_code",
            "fund_name",
            "entry_type",
            "amount",
            "debit_account",
            "credit_account",
            "source_module",
            "reference_no",
            "category",
            "description",
            "transaction_date",
            "reversal_of",
            "is_reversed",
            "reversal_tx_no",
            "created_by",
            "created_by_name",
            "created_at",
        ]
        read_only_fields = fields

    def get_is_reversed(self, obj) -> bool:
        return hasattr(obj, "reversal_entry") and obj.reversal_entry is not None

    def get_reversal_tx_no(self, obj) -> str | None:
        if hasattr(obj, "reversal_entry") and obj.reversal_entry is not None:
            return obj.reversal_entry.tx_no
        return None


class CreateDonationSerializer(serializers.Serializer):
    fund_code = serializers.CharField()
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    description = serializers.CharField()
    reference_no = serializers.CharField(required=False, allow_blank=True, default="")
    category = serializers.CharField(required=False, allow_blank=True, default="DONATION")
    transaction_date = serializers.DateField(required=False)


class ReverseTransactionSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=3)


class ExpenseVoucherSerializer(serializers.ModelSerializer):
    fund_code = serializers.CharField(source="fund.code", read_only=True)
    tx_no = serializers.CharField(source="transaction.tx_no", read_only=True)
    recorded_by_name = serializers.CharField(source="recorded_by.username", read_only=True)

    class Meta:
        model = ExpenseVoucher
        fields = [
            "id",
            "voucher_no",
            "fund",
            "fund_code",
            "payee",
            "category",
            "amount",
            "expense_date",
            "description",
            "tx_no",
            "recorded_by",
            "recorded_by_name",
            "created_at",
        ]
        read_only_fields = ["id", "voucher_no", "tx_no", "recorded_by", "created_at"]
