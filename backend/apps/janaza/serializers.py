from rest_framework import serializers

from apps.janaza.models import JanazaRecord


class JanazaRecordSerializer(serializers.ModelSerializer):
    member_name = serializers.CharField(source="member.full_name", read_only=True)
    member_nic = serializers.CharField(source="member.nic", read_only=True)
    household_code = serializers.CharField(source="household.household_id", read_only=True)
    street_zone = serializers.CharField(source="household.street_zone", read_only=True)
    tx_no = serializers.CharField(source="welfare_transaction.tx_no", read_only=True)
    sms_batch_no = serializers.CharField(source="sms_batch.batch_no", read_only=True)
    sms_total = serializers.IntegerField(source="sms_batch.total_count", read_only=True)
    sms_sent = serializers.IntegerField(source="sms_batch.sent_count", read_only=True)
    sms_failed = serializers.IntegerField(source="sms_batch.failed_count", read_only=True)
    recorded_by_name = serializers.CharField(source="recorded_by.username", read_only=True)

    class Meta:
        model = JanazaRecord
        fields = [
            "id",
            "case_no",
            "member",
            "member_name",
            "member_nic",
            "household",
            "household_code",
            "street_zone",
            "date_of_death",
            "time_of_death",
            "janaza_prayer_time",
            "prayer_location",
            "burial_ground",
            "burial_plot_no",
            "cause_of_death",
            "next_of_kin_name",
            "next_of_kin_phone",
            "welfare_payout_amount",
            "welfare_fund_code",
            "tx_no",
            "sms_batch",
            "sms_batch_no",
            "sms_total",
            "sms_sent",
            "sms_failed",
            "notes",
            "recorded_by",
            "recorded_by_name",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "case_no",
            "household",
            "tx_no",
            "sms_batch",
            "recorded_by",
            "created_at",
        ]
