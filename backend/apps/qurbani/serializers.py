from rest_framework import serializers

from apps.qurbani.models import QurbaniAllocation, QurbaniCampaign, QurbaniDonorAnimal


class QurbaniCampaignSerializer(serializers.ModelSerializer):
    donor_count = serializers.IntegerField(read_only=True)
    allocation_count = serializers.IntegerField(read_only=True)
    claimed_count = serializers.IntegerField(read_only=True)
    locked_by_name = serializers.CharField(source="locked_by.username", read_only=True)

    class Meta:
        model = QurbaniCampaign
        fields = [
            "id",
            "name",
            "year",
            "total_meat_stock_kg",
            "status",
            "locked_at",
            "locked_by",
            "locked_by_name",
            "notes",
            "donor_count",
            "allocation_count",
            "claimed_count",
            "created_at",
        ]
        read_only_fields = ["id", "status", "locked_at", "locked_by", "created_at"]


class QurbaniDonorAnimalSerializer(serializers.ModelSerializer):
    household_code = serializers.CharField(source="household.household_id", read_only=True)

    class Meta:
        model = QurbaniDonorAnimal
        fields = [
            "id",
            "campaign",
            "tag_number",
            "donor_name",
            "donor_phone",
            "household",
            "household_code",
            "animal_type",
            "share_type",
            "shares_count",
            "estimated_meat_kg",
            "contribution_amount",
            "behalf_of_names",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class QurbaniAllocationSerializer(serializers.ModelSerializer):
    household_code = serializers.CharField(source="household.household_id", read_only=True)
    head_name = serializers.CharField(source="household.head_name", read_only=True)
    street_zone = serializers.CharField(source="household.street_zone", read_only=True)
    claimed_by_name = serializers.CharField(source="claimed_by.username", read_only=True)

    class Meta:
        model = QurbaniAllocation
        fields = [
            "id",
            "campaign",
            "household",
            "household_code",
            "head_name",
            "street_zone",
            "living_members_snapshot",
            "zakat_bonus_applied",
            "base_weight_kg",
            "bonus_weight_kg",
            "allocated_weight_kg",
            "is_claimed",
            "claimed_at",
            "claimed_by",
            "claimed_by_name",
        ]
        read_only_fields = fields
