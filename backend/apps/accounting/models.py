from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from apps.ops.models import BaseModel


class FundCode(models.TextChoices):
    SANDHA = "SANDHA", "Sandha Fund"
    ZAKAT = "ZAKAT", "Zakat Fund"
    FITRAH = "FITRAH", "Fitrah Fund"
    SADAKAH = "SADAKAH", "Sadakah Fund"
    JUMMA_TILL = "JUMMA_TILL", "Jumma Till Fund"


class Fund(BaseModel):
    """Strictly isolated mosque fund. No cross-fund transfers permitted."""

    code = models.CharField(max_length=20, choices=FundCode.choices, unique=True, db_index=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "accounting_fund"
        ordering = ["code"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(code__in=["SANDHA", "ZAKAT", "FITRAH", "SADAKAH", "JUMMA_TILL"]),
                name="accounting_fund_valid_code",
            )
        ]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class FundTransaction(models.Model):
    """Immutable double-entry ledger row scoped to exactly ONE isolated Fund.

    Corrections must use explicit reversal rows referencing `reversal_of`.
    Immutability is enforced BOTH here in save()/delete() AND via SQLite
    BEFORE UPDATE / BEFORE DELETE triggers installed in a migration.
    """

    class EntryType(models.TextChoices):
        CREDIT = "CREDIT", "Credit (Inflow)"
        DEBIT = "DEBIT", "Debit (Outflow)"

    class SourceModule(models.TextChoices):
        SANDHA = "SANDHA", "Sandha Collection"
        JUMMA_TILL = "JUMMA_TILL", "Jumma Till Count"
        DONATION = "DONATION", "Direct Donation"
        EXPENSE = "EXPENSE", "Expense Voucher"
        JANAZA = "JANAZA", "Janaza Welfare Payout"
        REVERSAL = "REVERSAL", "Ledger Reversal"
        OPENING = "OPENING", "Opening Balance"

    tx_no = models.CharField(max_length=40, unique=True, db_index=True)
    fund = models.ForeignKey(
        Fund,
        on_delete=models.PROTECT,
        related_name="transactions",
    )
    entry_type = models.CharField(max_length=10, choices=EntryType.choices, db_index=True)
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    # Double-entry account pairing within the SAME fund
    debit_account = models.CharField(max_length=60, default="CASH_ON_HAND")
    credit_account = models.CharField(max_length=60, default="FUND_INCOME")
    source_module = models.CharField(max_length=20, choices=SourceModule.choices, db_index=True)
    reference_no = models.CharField(max_length=80, blank=True, default="", db_index=True)
    category = models.CharField(max_length=80, blank=True, default="")
    description = models.TextField()
    transaction_date = models.DateField(db_index=True)
    reversal_of = models.OneToOneField(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="reversal_entry",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_fund_transactions",
    )
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        db_table = "accounting_fund_transaction"
        ordering = ["-transaction_date", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=Decimal("0.00")),
                name="accounting_tx_positive_amount",
            ),
            models.CheckConstraint(
                condition=models.Q(entry_type__in=["CREDIT", "DEBIT"]),
                name="accounting_tx_valid_entry_type",
            ),
        ]

    def clean(self) -> None:
        if self.amount is None or self.amount <= Decimal("0.00"):
            raise ValidationError("Transaction amount must be positive.")
        if self.reversal_of_id and self.reversal_of.fund_id != self.fund_id:
            raise ValidationError("Reversal must belong to the exact same fund (no cross-fund transfers).")
        if self.debit_account == self.credit_account:
            raise ValidationError("Debit and credit accounts must differ in double-entry posting.")

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValidationError(
                "FundTransaction rows are immutable. Create a reversal transaction instead of editing."
            )
        self.full_clean()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            "FundTransaction rows are immutable and cannot be deleted. Create a reversal transaction instead."
        )

    def __str__(self) -> str:
        return f"{self.tx_no} | {self.fund.code} | {self.entry_type} {self.amount}"


class ExpenseVoucher(BaseModel):
    voucher_no = models.CharField(max_length=40, unique=True, db_index=True)
    fund = models.ForeignKey(Fund, on_delete=models.PROTECT, related_name="expenses")
    payee = models.CharField(max_length=150)
    category = models.CharField(max_length=80)
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    expense_date = models.DateField(db_index=True)
    description = models.TextField()
    transaction = models.OneToOneField(
        FundTransaction,
        on_delete=models.PROTECT,
        related_name="expense_voucher",
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_expenses",
    )

    class Meta:
        db_table = "accounting_expense_voucher"
        ordering = ["-expense_date", "-id"]

    def __str__(self) -> str:
        return f"{self.voucher_no} - {self.fund.code} ({self.amount})"
