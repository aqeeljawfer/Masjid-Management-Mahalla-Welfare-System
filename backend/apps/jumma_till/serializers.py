from rest_framework import serializers

from apps.jumma_till.models import JummaTillCount


class JummaTillCountSerializer(serializers.ModelSerializer):
    tx_no = serializers.CharField(source="fund_transaction.tx_no", read_only=True)
    recorded_by_name = serializers.CharField(source="recorded_by.username", read_only=True)

    class Meta:
        model = JummaTillCount
        fields = [
            "id",
            "count_no",
            "collection_date",
            "note_counts",
            "coin_counts",
            "notes_total",
            "coins_total",
            "grand_total",
            "counter_name",
            "verifier_name",
            "notes",
            "tx_no",
            "recorded_by",
            "recorded_by_name",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "count_no",
            "notes_total",
            "coins_total",
            "grand_total",
            "tx_no",
            "recorded_by",
            "created_at",
        ]
