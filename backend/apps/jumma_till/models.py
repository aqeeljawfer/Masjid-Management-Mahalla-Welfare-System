from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.accounting.models import FundTransaction
from apps.ops.models import BaseModel

LKR_NOTE_DENOMINATIONS = (5000, 1000, 500, 100, 50, 20)
LKR_COIN_DENOMINATIONS = (20, 10, 5, 2, 1)


class JummaTillCount(BaseModel):
    count_no = models.CharField(max_length=40, unique=True, db_index=True)
    collection_date = models.DateField(db_index=True)
    # Denomination counts stored as {"5000": 4, "1000": 12, ...}
    note_counts = models.JSONField(default=dict)
    coin_counts = models.JSONField(default=dict)
    notes_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    coins_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    grand_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    counter_name = models.CharField(max_length=150)
    verifier_name = models.CharField(max_length=150)
    notes = models.TextField(blank=True, default="")
    fund_transaction = models.OneToOneField(
        FundTransaction,
        on_delete=models.PROTECT,
        related_name="jumma_till_count",
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_jumma_tills",
    )

    class Meta:
        db_table = "jumma_till_count"
        ordering = ["-collection_date", "-id"]

    def __str__(self) -> str:
        return f"{self.count_no} ({self.collection_date}) LKR {self.grand_total}"
