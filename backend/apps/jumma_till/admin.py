from django.contrib import admin

from apps.jumma_till.models import JummaTillCount


@admin.register(JummaTillCount)
class JummaTillCountAdmin(admin.ModelAdmin):
    list_display = ("count_no", "collection_date", "notes_total", "coins_total", "grand_total", "counter_name", "verifier_name")
