from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.accounting.models import FundCode, FundTransaction
from apps.accounting.services import get_fund_by_code, record_fund_transaction
from apps.jumma_till.models import (
    LKR_COIN_DENOMINATIONS,
    LKR_NOTE_DENOMINATIONS,
    JummaTillCount,
)
from apps.ops.services import log_audit
from apps.ops.utils import colombo_today


def _next_count_no() -> str:
    year = colombo_today().year
    prefix = f"JMT-{year}-"
    seq = JummaTillCount.all_objects.filter(count_no__startswith=prefix).count() + 1
    while JummaTillCount.all_objects.filter(count_no=f"{prefix}{seq:04d}").exists():
        seq += 1
    return f"{prefix}{seq:04d}"


def _sum_denominations(raw_counts: dict, allowed_denoms: tuple[int, ...], label: str) -> tuple[dict, Decimal]:
    cleaned: dict[str, int] = {}
    total = Decimal("0.00")
    for denom in allowed_denoms:
        key = str(denom)
        qty_raw = raw_counts.get(key, 0)
        try:
            qty = int(qty_raw)
        except (TypeError, ValueError):
            raise ValidationError(f"Invalid quantity for {label} Rs. {denom}.")
        if qty < 0:
            raise ValidationError(f"Quantity for {label} Rs. {denom} cannot be negative.")
        cleaned[key] = qty
        total += Decimal(denom) * Decimal(qty)
    return cleaned, total.quantize(Decimal("0.01"))


@transaction.atomic
def record_jumma_till_count(
    *,
    collection_date,
    note_counts: dict,
    coin_counts: dict,
    counter_name: str,
    verifier_name: str,
    notes: str = "",
    actor,
    ip_address: str | None = None,
) -> JummaTillCount:
    counter = (counter_name or "").strip()
    verifier = (verifier_name or "").strip()
    if not counter or not verifier:
        raise ValidationError("Both Counter Name and Verifier Name are required for dual signoff.")
    if counter.lower() == verifier.lower():
        raise ValidationError("Counter Name and Verifier Name must be two different people.")

    cleaned_notes, notes_total = _sum_denominations(note_counts or {}, LKR_NOTE_DENOMINATIONS, "note")
    cleaned_coins, coins_total = _sum_denominations(coin_counts or {}, LKR_COIN_DENOMINATIONS, "coin")
    grand_total = (notes_total + coins_total).quantize(Decimal("0.01"))
    if grand_total <= Decimal("0.00"):
        raise ValidationError("Jumma Till grand total must be greater than zero.")

    count_no = _next_count_no()
    fund = get_fund_by_code(FundCode.JUMMA_TILL)
    tx = record_fund_transaction(
        fund=fund,
        entry_type=FundTransaction.EntryType.CREDIT,
        amount=grand_total,
        source_module=FundTransaction.SourceModule.JUMMA_TILL,
        description=(
            f"Jumma Till collection ({collection_date}) | "
            f"Notes LKR {notes_total}, Coins LKR {coins_total} | "
            f"Counted by {counter}, Verified by {verifier}"
        ),
        created_by=actor,
        transaction_date=collection_date,
        reference_no=count_no,
        category="JUMMA_COLLECTION",
        debit_account="JUMMA_TILL_CASH",
        credit_account="JUMMA_TILL_INCOME",
        ip_address=ip_address,
    )

    till = JummaTillCount.objects.create(
        count_no=count_no,
        collection_date=collection_date,
        note_counts=cleaned_notes,
        coin_counts=cleaned_coins,
        notes_total=notes_total,
        coins_total=coins_total,
        grand_total=grand_total,
        counter_name=counter,
        verifier_name=verifier,
        notes=notes,
        fund_transaction=tx,
        recorded_by=actor,
    )
    log_audit(
        user=actor,
        action="JUMMA_TILL_COUNTED",
        entity_type="JummaTillCount",
        entity_id=count_no,
        new_value={
            "collection_date": str(collection_date),
            "notes_total": str(notes_total),
            "coins_total": str(coins_total),
            "grand_total": str(grand_total),
            "counter_name": counter,
            "verifier_name": verifier,
            "tx_no": tx.tx_no,
        },
        ip_address=ip_address,
    )
    return till
