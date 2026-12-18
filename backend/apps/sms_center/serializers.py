from rest_framework import serializers

from apps.sms_center.models import SmsBatch, SmsOutbox


class SmsBatchSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source="created_by.username", read_only=True)

    class Meta:
        model = SmsBatch
        fields = [
            "id",
            "batch_no",
            "title",
            "category",
            "language",
            "provider",
            "total_count",
            "sent_count",
            "failed_count",
            "created_by",
            "created_by_name",
            "created_at",
        ]


class SmsOutboxSerializer(serializers.ModelSerializer):
    batch_no = serializers.CharField(source="batch.batch_no", read_only=True)

    class Meta:
        model = SmsOutbox
        fields = [
            "id",
            "batch",
            "batch_no",
            "recipient_phone",
            "recipient_name",
            "message",
            "language",
            "provider",
            "status",
            "attempts",
            "max_attempts",
            "next_retry_at",
            "sent_at",
            "gateway_response",
            "reference_type",
            "reference_id",
            "created_at",
        ]
