from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum

from apps.accounting.models import ExpenseVoucher, Fund, FundTransaction
from apps.ops.services import log_audit
from apps.ops.utils import colombo_today


def _next_tx_no(fund_code: str) -> str:
    year = colombo_today().year
    prefix = f"TX-{fund_code}-{year}-"
    seq = FundTransaction.objects.filter(tx_no__startswith=prefix).count() + 1
    while FundTransaction.objects.filter(tx_no=f"{prefix}{seq:05d}").exists():
        seq += 1
    return f"{prefix}{seq:05d}"


def _next_voucher_no() -> str:
    year = colombo_today().year
    prefix = f"EXP-{year}-"
    seq = ExpenseVoucher.all_objects.filter(voucher_no__startswith=prefix).count() + 1
    while ExpenseVoucher.all_objects.filter(voucher_no=f"{prefix}{seq:05d}").exists():
        seq += 1
    return f"{prefix}{seq:05d}"


def get_fund_by_code(code: str) -> Fund:
    fund = Fund.objects.alive().filter(code=code).first()
    if not fund:
        raise ValidationError(f"Fund '{code}' does not exist. Run seed_mmws first.")
    return fund


def calculate_fund_balance(fund: Fund) -> dict[str, Decimal]:
    agg = fund.transactions.aggregate(
        credits=Sum("amount", filter=models_q_credit()),
        debits=Sum("amount", filter=models_q_debit()),
    )
    credits = agg["credits"] or Decimal("0.00")
    debits = agg["debits"] or Decimal("0.00")
    return {
        "total_credits": credits,
        "total_debits": debits,
        "balance": credits - debits,
    }


def models_q_credit():
    from django.db.models import Q

    return Q(entry_type=FundTransaction.EntryType.CREDIT)


def models_q_debit():
    from django.db.models import Q

    return Q(entry_type=FundTransaction.EntryType.DEBIT)


@transaction.atomic
def record_fund_transaction(
    *,
    fund: Fund,
    entry_type: str,
    amount: Decimal,
    source_module: str,
    description: str,
    created_by,
    transaction_date=None,
    reference_no: str = "",
    category: str = "",
    debit_account: str | None = None,
    credit_account: str | None = None,
    reversal_of: FundTransaction | None = None,
    ip_address: str | None = None,
) -> FundTransaction:
    if amount <= Decimal("0.00"):
        raise ValidationError("Transaction amount must be strictly positive.")

    tx_date = transaction_date or colombo_today()
    if entry_type == FundTransaction.EntryType.CREDIT:
        dr = debit_account or f"{fund.code}_CASH"
        cr = credit_account or f"{fund.code}_INCOME"
    else:
        dr = debit_account or f"{fund.code}_EXPENSE"
        cr = credit_account or f"{fund.code}_CASH"

    tx = FundTransaction(
        tx_no=_next_tx_no(fund.code),
        fund=fund,
        entry_type=entry_type,
        amount=Decimal(amount).quantize(Decimal("0.01")),
        debit_account=dr,
        credit_account=cr,
        source_module=source_module,
        reference_no=reference_no,
        category=category or source_module,
        description=description,
        transaction_date=tx_date,
        reversal_of=reversal_of,
        created_by=created_by,
    )
    tx.save()

    log_audit(
        user=created_by,
        action="FUND_TX_POSTED",
        entity_type="FundTransaction",
        entity_id=tx.tx_no,
        new_value={
            "fund": fund.code,
            "entry_type": entry_type,
            "amount": str(tx.amount),
            "debit_account": tx.debit_account,
            "credit_account": tx.credit_account,
            "source_module": source_module,
            "reference_no": reference_no,
            "reversal_of": reversal_of.tx_no if reversal_of else None,
        },
        ip_address=ip_address,
    )
    return tx


@transaction.atomic
def reverse_fund_transaction(
    *,
    original: FundTransaction,
    reason: str,
    actor,
    ip_address: str | None = None,
) -> FundTransaction:
    if hasattr(original, "reversal_entry") and original.reversal_entry is not None:
        raise ValidationError(f"Transaction {original.tx_no} has already been reversed.")
    if not reason or not reason.strip():
        raise ValidationError("A reversal reason is required.")

    opposite_type = (
        FundTransaction.EntryType.DEBIT
        if original.entry_type == FundTransaction.EntryType.CREDIT
        else FundTransaction.EntryType.CREDIT
    )
    reversal = record_fund_transaction(
        fund=original.fund,
        entry_type=opposite_type,
        amount=original.amount,
        source_module=FundTransaction.SourceModule.REVERSAL,
        description=f"REVERSAL of {original.tx_no}: {reason.strip()}",
        created_by=actor,
        transaction_date=colombo_today(),
        reference_no=original.tx_no,
        category="REVERSAL",
        debit_account=original.credit_account,
        credit_account=original.debit_account,
        reversal_of=original,
        ip_address=ip_address,
    )
    return reversal


@transaction.atomic
def record_expense(
    *,
    fund: Fund,
    payee: str,
    category: str,
    amount: Decimal,
    description: str,
    actor,
    expense_date=None,
    ip_address: str | None = None,
) -> ExpenseVoucher:
    exp_date = expense_date or colombo_today()
    voucher_no = _next_voucher_no()
    tx = record_fund_transaction(
        fund=fund,
        entry_type=FundTransaction.EntryType.DEBIT,
        amount=amount,
        source_module=FundTransaction.SourceModule.EXPENSE,
        description=f"Expense to {payee} ({category}): {description}",
        created_by=actor,
        transaction_date=exp_date,
        reference_no=voucher_no,
        category=category,
        ip_address=ip_address,
    )
    voucher = ExpenseVoucher.objects.create(
        voucher_no=voucher_no,
        fund=fund,
        payee=payee,
        category=category,
        amount=Decimal(amount).quantize(Decimal("0.01")),
        expense_date=exp_date,
        description=description,
        transaction=tx,
        recorded_by=actor,
    )
    return voucher


@transaction.atomic
def reject_cross_fund_transfer(*args, **kwargs):
    raise ValidationError(
        "Cross-fund transfers are strictly prohibited by MMWS policy. "
        "Each of the 5 funds (SANDHA, ZAKAT, FITRAH, SADAKAH, JUMMA_TILL) is isolated."
    )


def get_monthly_balance_sheet(year: int, month: int) -> dict:
    from datetime import date

    start_date = date(year, month, 1)
    if month == 12:
        end_date = date(year + 1, 1, 1)
    else:
        end_date = date(year, month + 1, 1)

    funds_summary = []
    grand_opening = Decimal("0.00")
    grand_credits = Decimal("0.00")
    grand_debits = Decimal("0.00")
    grand_closing = Decimal("0.00")

    for fund in Fund.objects.alive().order_by("code"):
        opening_agg = fund.transactions.filter(transaction_date__lt=start_date).aggregate(
            c=Sum("amount", filter=models_q_credit()),
            d=Sum("amount", filter=models_q_debit()),
        )
        opening = (opening_agg["c"] or Decimal("0.00")) - (opening_agg["d"] or Decimal("0.00"))

        period_agg = fund.transactions.filter(
            transaction_date__gte=start_date, transaction_date__lt=end_date
        ).aggregate(
            c=Sum("amount", filter=models_q_credit()),
            d=Sum("amount", filter=models_q_debit()),
        )
        credits = period_agg["c"] or Decimal("0.00")
        debits = period_agg["d"] or Decimal("0.00")
        closing = opening + credits - debits

        grand_opening += opening
        grand_credits += credits
        grand_debits += debits
        grand_closing += closing

        funds_summary.append(
            {
                "fund_code": fund.code,
                "fund_name": fund.name,
                "opening_balance": str(opening),
                "total_credits": str(credits),
                "total_debits": str(debits),
                "closing_balance": str(closing),
            }
        )

    return {
        "year": year,
        "month": month,
        "timezone": "Asia/Colombo",
        "funds": funds_summary,
        "totals": {
            "opening_balance": str(grand_opening),
            "total_credits": str(grand_credits),
            "total_debits": str(grand_debits),
            "closing_balance": str(grand_closing),
        },
    }
