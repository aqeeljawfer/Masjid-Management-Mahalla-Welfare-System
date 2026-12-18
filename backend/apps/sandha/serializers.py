from rest_framework import serializers

from apps.sandha.models import SandhaAssessment, SandhaPayment


class SandhaAssessmentSerializer(serializers.ModelSerializer):
    household_code = serializers.CharField(source="household.household_id", read_only=True)
    head_name = serializers.CharField(source="household.head_name", read_only=True)
    street_zone = serializers.CharField(source="household.street_zone", read_only=True)
    balance = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = SandhaAssessment
        fields = [
            "id",
            "household",
            "household_code",
            "head_name",
            "street_zone",
            "year",
            "month",
            "amount_due",
            "amount_paid",
            "balance",
            "status",
        ]


class SandhaPaymentSerializer(serializers.ModelSerializer):
    household_code = serializers.CharField(source="household.household_id", read_only=True)
    head_name = serializers.CharField(source="household.head_name", read_only=True)
    tx_no = serializers.CharField(source="fund_transaction.tx_no", read_only=True)
    collected_by_name = serializers.CharField(source="collected_by.username", read_only=True)

    class Meta:
        model = SandhaPayment
        fields = [
            "id",
            "receipt_no",
            "household",
            "household_code",
            "head_name",
            "payment_type",
            "payment_method",
            "total_amount",
            "months_covered",
            "payment_date",
            "notes",
            "tx_no",
            "collected_by",
            "collected_by_name",
            "created_at",
        ]


class RecordSandhaPaymentSerializer(serializers.Serializer):
    household = serializers.IntegerField()
    payment_type = serializers.ChoiceField(choices=SandhaPayment.PaymentType.choices)
    payment_method = serializers.ChoiceField(
        choices=SandhaPayment.PaymentMethod.choices,
        default=SandhaPayment.PaymentMethod.CASH,
    )
    periods = serializers.ListField(child=serializers.DictField(), min_length=1)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    payment_date = serializers.DateField(required=False)
