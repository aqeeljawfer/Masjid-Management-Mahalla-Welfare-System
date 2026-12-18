from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from apps.households.models import Household
from apps.ops.models import BaseModel


class QurbaniCampaign(BaseModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        LOCKED = "LOCKED", "Locked for Distribution"
        COMPLETED = "COMPLETED", "Completed"

    name = models.CharField(max_length=150)
    year = models.PositiveIntegerField(db_index=True)
    total_meat_stock_kg = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT, db_index=True)
    locked_at = models.DateTimeField(null=True, blank=True)
    locked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="locked_qurbani_campaigns",
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "qurbani_campaign"
        ordering = ["-year", "-id"]

    def __str__(self) -> str:
        return f"{self.name} ({self.year}) [{self.status}]"


class QurbaniDonorAnimal(BaseModel):
    class ShareType(models.TextChoices):
        FULL_ANIMAL = "FULL_ANIMAL", "Full Animal"
        HISSA = "HISSA", "Hissa Share (1/7)"

    class AnimalType(models.TextChoices):
        COW = "COW", "Cow / Bull"
        GOAT = "GOAT", "Goat / Sheep"
        CAMEL = "CAMEL", "Camel"

    campaign = models.ForeignKey(
        QurbaniCampaign,
        on_delete=models.PROTECT,
        related_name="donors",
    )
    tag_number = models.CharField(max_length=40, db_index=True)
    donor_name = models.CharField(max_length=150)
    donor_phone = models.CharField(max_length=24, blank=True, default="")
    household = models.ForeignKey(
        Household,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="qurbani_donations",
    )
    animal_type = models.CharField(max_length=12, choices=AnimalType.choices, default=AnimalType.COW)
    share_type = models.CharField(max_length=16, choices=ShareType.choices, default=ShareType.HISSA)
    shares_count = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    estimated_meat_kg = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    contribution_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    behalf_of_names = models.TextField(blank=True, default="")

    class Meta:
        db_table = "qurbani_donor_animal"
        ordering = ["tag_number", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["campaign", "tag_number"],
                condition=models.Q(is_deleted=False),
                name="unique_qurbani_campaign_tag",
            )
        ]

    def __str__(self) -> str:
        return f"{self.tag_number} - {self.donor_name} ({self.share_type})"


class QurbaniAllocation(BaseModel):
    campaign = models.ForeignKey(
        QurbaniCampaign,
        on_delete=models.PROTECT,
        related_name="allocations",
    )
    household = models.ForeignKey(
        Household,
        on_delete=models.PROTECT,
        related_name="qurbani_allocations",
    )
    living_members_snapshot = models.PositiveIntegerField(default=0)
    zakat_bonus_applied = models.BooleanField(default=False)
    base_weight_kg = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    bonus_weight_kg = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    allocated_weight_kg = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    is_claimed = models.BooleanField(default=False, db_index=True)
    claimed_at = models.DateTimeField(null=True, blank=True)
    claimed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="verified_qurbani_claims",
    )
    claim_key = models.CharField(max_length=100, blank=True, default="")

    class Meta:
        db_table = "qurbani_allocation"
        ordering = ["household__household_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["campaign", "household"],
                name="unique_qurbani_campaign_household",
            )
        ]

    def __str__(self) -> str:
        return f"{self.campaign.year} | {self.household.household_id} -> {self.allocated_weight_kg} kg"
