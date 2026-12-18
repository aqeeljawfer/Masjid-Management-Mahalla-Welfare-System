from django.contrib import admin

from apps.qurbani.models import QurbaniAllocation, QurbaniCampaign, QurbaniDonorAnimal


@admin.register(QurbaniCampaign)
class QurbaniCampaignAdmin(admin.ModelAdmin):
    list_display = ("name", "year", "total_meat_stock_kg", "status")


@admin.register(QurbaniDonorAnimal)
class QurbaniDonorAnimalAdmin(admin.ModelAdmin):
    list_display = ("tag_number", "donor_name", "campaign", "animal_type", "share_type", "estimated_meat_kg")


@admin.register(QurbaniAllocation)
class QurbaniAllocationAdmin(admin.ModelAdmin):
    list_display = ("campaign", "household", "living_members_snapshot", "zakat_bonus_applied", "allocated_weight_kg", "is_claimed")
