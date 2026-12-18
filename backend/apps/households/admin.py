from django.contrib import admin

from apps.households.models import Certificate, Household, Member


@admin.register(Household)
class HouseholdAdmin(admin.ModelAdmin):
    list_display = ("household_id", "head_name", "street_zone", "phone", "zakat_eligible", "sandha_status")
    list_filter = ("street_zone", "zakat_eligible", "sandha_status")
    search_fields = ("household_id", "head_name", "phone")


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ("full_name", "nic", "household", "relationship", "blood_group", "living_status")
    list_filter = ("living_status", "blood_group", "relationship")
    search_fields = ("full_name", "nic", "household__household_id")


@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display = ("certificate_no", "certificate_type", "member", "issued_date", "issued_by")
    list_filter = ("certificate_type", "issued_date")
    search_fields = ("certificate_no", "member__full_name")
