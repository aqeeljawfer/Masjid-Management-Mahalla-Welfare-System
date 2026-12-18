from django.contrib import admin

from apps.janaza.models import JanazaRecord


@admin.register(JanazaRecord)
class JanazaRecordAdmin(admin.ModelAdmin):
    list_display = ("case_no", "member", "household", "date_of_death", "burial_plot_no", "welfare_payout_amount")
    search_fields = ("case_no", "member__full_name", "burial_plot_no")
