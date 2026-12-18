from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.accounting.models import FundTransaction
from apps.households.models import Household, Member
from apps.ops.models import BaseModel
from apps.sms_center.models import SmsBatch


class JanazaRecord(BaseModel):
    case_no = models.CharField(max_length=40, unique=True, db_index=True)
    member = models.OneToOneField(
        Member,
        on_delete=models.PROTECT,
        related_name="janaza_record",
    )
    household = models.ForeignKey(
        Household,
        on_delete=models.PROTECT,
        related_name="janaza_records",
    )
    date_of_death = models.DateField(db_index=True)
    time_of_death = models.TimeField(null=True, blank=True)
    janaza_prayer_time = models.DateTimeField(null=True, blank=True)
    prayer_location = models.CharField(max_length=160, blank=True, default="")
    burial_ground = models.CharField(max_length=160, default="Mahalla Burial Ground")
    burial_plot_no = models.CharField(max_length=60, blank=True, default="")
    cause_of_death = models.CharField(max_length=200, blank=True, default="")
    next_of_kin_name = models.CharField(max_length=150, blank=True, default="")
    next_of_kin_phone = models.CharField(max_length=24, blank=True, default="")
    welfare_payout_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    welfare_fund_code = models.CharField(max_length=20, blank=True, default="SADAKAH")
    welfare_transaction = models.OneToOneField(
        FundTransaction,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="janaza_record",
    )
    sms_batch = models.ForeignKey(
        SmsBatch,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="janaza_records",
    )
    notes = models.TextField(blank=True, default="")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_janazas",
    )

    class Meta:
        db_table = "janaza_record"
        ordering = ["-date_of_death", "-id"]

    def __str__(self) -> str:
        return f"{self.case_no} - {self.member.full_name}"
