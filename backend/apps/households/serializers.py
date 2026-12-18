from rest_framework import serializers

from apps.households.models import Certificate, Household, Member, normalize_nic, validate_nic


class MemberSerializer(serializers.ModelSerializer):
    household_code = serializers.CharField(source="household.household_id", read_only=True)
    household_head = serializers.CharField(source="household.head_name", read_only=True)

    class Meta:
        model = Member
        fields = [
            "id",
            "household",
            "household_code",
            "household_head",
            "full_name",
            "nic",
            "date_of_birth",
            "gender",
            "relationship",
            "phone",
            "blood_group",
            "occupation",
            "living_status",
            "deceased_date",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_nic(self, value):
        if not value:
            return None
        normalized = normalize_nic(value)
        validate_nic(normalized)
        qs = Member.objects.filter(is_deleted=False, nic=normalized)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(f"A member with NIC {normalized} already exists.")
        return normalized


class HouseholdSerializer(serializers.ModelSerializer):
    living_member_count = serializers.IntegerField(read_only=True)
    total_member_count = serializers.IntegerField(read_only=True)
    effective_monthly_fee = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    members = MemberSerializer(many=True, read_only=True)

    class Meta:
        model = Household
        fields = [
            "id",
            "household_id",
            "head_name",
            "address",
            "street_zone",
            "phone",
            "whatsapp_phone",
            "preferred_language",
            "zakat_eligible",
            "zakat_approved_by",
            "zakat_approved_at",
            "sandha_status",
            "custom_sandha_fee",
            "effective_monthly_fee",
            "living_member_count",
            "total_member_count",
            "qr_payload",
            "notes",
            "members",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "household_id",
            "qr_payload",
            "zakat_approved_by",
            "zakat_approved_at",
            "created_at",
            "updated_at",
        ]


class HouseholdListSerializer(serializers.ModelSerializer):
    living_member_count = serializers.IntegerField(read_only=True)
    effective_monthly_fee = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = Household
        fields = [
            "id",
            "household_id",
            "head_name",
            "address",
            "street_zone",
            "phone",
            "preferred_language",
            "zakat_eligible",
            "sandha_status",
            "custom_sandha_fee",
            "effective_monthly_fee",
            "living_member_count",
            "qr_payload",
            "created_at",
        ]


class CertificateSerializer(serializers.ModelSerializer):
    member_name = serializers.CharField(source="member.full_name", read_only=True)
    member_nic = serializers.CharField(source="member.nic", read_only=True)
    household_code = serializers.CharField(source="household.household_id", read_only=True)
    issued_by_name = serializers.CharField(source="issued_by.username", read_only=True)
    certificate_type_display = serializers.CharField(source="get_certificate_type_display", read_only=True)

    class Meta:
        model = Certificate
        fields = [
            "id",
            "certificate_no",
            "certificate_type",
            "certificate_type_display",
            "household",
            "household_code",
            "member",
            "member_name",
            "member_nic",
            "purpose",
            "remarks",
            "issued_date",
            "issued_by",
            "issued_by_name",
            "qr_payload",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "certificate_no",
            "household",
            "issued_date",
            "issued_by",
            "qr_payload",
            "created_at",
        ]
