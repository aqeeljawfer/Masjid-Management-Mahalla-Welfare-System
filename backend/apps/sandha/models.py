from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.accounting.models import FundTransaction
from apps.households.models import Household
from apps.ops.models import BaseModel


class SandhaAssessment(BaseModel):
    """Monthly Sandha obligation generated on the 1st of each month (Asia/Colombo)."""

    class Status(models.TextChoices):
        UNPAID = "UNPAID", "Unpaid"
        PARTIAL = "PARTIAL", "Partial"
        PAID = "PAID", "Paid"
        EXEMPT = "EXEMPT", "Exempt"

    household = models.ForeignKey(
        Household,
        on_delete=models.PROTECT,
        related_name="sandha_assessments",
    )
    year = models.PositiveIntegerField(db_index=True)
    month = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(12)],
        db_index=True,
    )
    amount_due = models.DecimalField(max_digits=12, decimal_places=2)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.UNPAID, db_index=True)

    class Meta:
        db_table = "sandha_assessment"
        ordering = ["-year", "-month", "household__household_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["household", "year", "month"],
                name="unique_sandha_household_period",
            )
        ]

    @property
    def balance(self) -> Decimal:
        if self.status == self.Status.EXEMPT:
            return Decimal("0.00")
        return max(Decimal("0.00"), self.amount_due - self.amount_paid)

    def __str__(self) -> str:
        return f"{self.household.household_id} {self.year}-{self.month:02d} ({self.status})"


class SandhaPayment(BaseModel):
    class PaymentType(models.TextChoices):
        CURRENT = "CURRENT", "Current Month"
        ADVANCE = "ADVANCE", "Advance Payment"
        ARREARS = "ARREARS", "Arrears Clearance"

    class PaymentMethod(models.TextChoices):
        CASH = "CASH", "Cash"
        BANK = "BANK", "Bank Transfer"
        CHECK = "CHECK", "Cheque"

    receipt_no = models.CharField(max_length=40, unique=True, db_index=True)
    household = models.ForeignKey(
        Household,
        on_delete=models.PROTECT,
        related_name="sandha_payments",
    )
    payment_type = models.CharField(max_length=12, choices=PaymentType.choices, default=PaymentType.CURRENT)
    payment_method = models.CharField(max_length=12, choices=PaymentMethod.choices, default=PaymentMethod.CASH)
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    months_covered = models.JSONField(default=list)  # list of {"year": 2026, "month": 12, "amount": "1000.00"}
    payment_date = models.DateField(db_index=True)
    notes = models.TextField(blank=True, default="")
    fund_transaction = models.OneToOneField(
        FundTransaction,
        on_delete=models.PROTECT,
        related_name="sandha_payment",
    )
    collected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="collected_sandha_payments",
    )

    class Meta:
        db_table = "sandha_payment"
        ordering = ["-payment_date", "-id"]

    def __str__(self) -> str:
        return f"{self.receipt_no} - {self.household.household_id} (LKR {self.total_amount})"
