from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.accounting.models import FundCode, FundTransaction
from apps.accounting.services import get_fund_by_code, record_fund_transaction
from apps.households.models import Household
from apps.ops.services import get_setting_value, log_audit, update_setting
from apps.ops.utils import colombo_now, colombo_today, get_mosque_metadata
from apps.sandha.models import SandhaAssessment, SandhaPayment
from apps.sms_center.services import enqueue_bulk_sms

REMINDER_TEMPLATES = {
    "EN": (
        "Assalamu Alaikum {head_name} ({hh_id}). Your Sandha contribution has "
        "{months} month(s) in arrears totaling LKR {total_due}. Please settle at {mosque} office. Jazakallah Khair."
    ),
    "SI": (
        "අස්සලාමු අලෛකුම් {head_name} ({hh_id}). ඔබේ සන්දා ගෙවීම් මාස {months} ක් "
        "හිඟව පවතී (රු. {total_due}). කරුණාකර {mosque} කාර්යාලයේදී පියවන්න. ස්තූතියි."
    ),
    "TA": (
        "அஸ்ஸலாமு அலைக்கும் {head_name} ({hh_id}). உங்கள் சந்தா தொகை {months} மாதங்களாக "
        "நிலுவையில் உள்ளது (ரூ. {total_due}). தயவுசெய்து {mosque} அலுவலகத்தில் செலுத்தவும். நன்றி."
    ),
}


def get_standard_sandha_fee() -> Decimal:
    raw = get_setting_value("SANDHA_STANDARD_FEE_LKR", str(settings.SANDHA_STANDARD_FEE_LKR))
    return Decimal(raw).quantize(Decimal("0.01"))


def get_arrears_threshold_months() -> int:
    raw = get_setting_value("SANDHA_ARREARS_THRESHOLD_MONTHS", str(settings.SANDHA_ARREARS_THRESHOLD_MONTHS))
    return int(raw)


def _effective_fee_for_household(hh: Household, standard_fee: Decimal) -> Decimal:
    if hh.sandha_status == Household.SandhaStatus.EXEMPT or hh.zakat_eligible:
        return Decimal("0.00")
    if hh.sandha_status == Household.SandhaStatus.CUSTOM and hh.custom_sandha_fee is not None:
        return hh.custom_sandha_fee
    return standard_fee


def _next_receipt_no() -> str:
    year = colombo_today().year
    prefix = f"SND-{year}-"
    seq = SandhaPayment.all_objects.filter(receipt_no__startswith=prefix).count() + 1
    while SandhaPayment.all_objects.filter(receipt_no=f"{prefix}{seq:05d}").exists():
        seq += 1
    return f"{prefix}{seq:05d}"


@transaction.atomic
def update_standard_sandha_fee(*, new_fee: Decimal, threshold_months: int | None, actor) -> dict:
    if new_fee <= Decimal("0.00"):
        raise ValidationError("Standard Sandha fee must be positive.")
    update_setting(
        key="SANDHA_STANDARD_FEE_LKR",
        value=str(Decimal(new_fee).quantize(Decimal("0.01"))),
        description="Standard monthly Sandha fee in LKR",
        user=actor,
    )
    if threshold_months is not None:
        if threshold_months < 1:
            raise ValidationError("Arrears threshold must be at least 1 month.")
        update_setting(
            key="SANDHA_ARREARS_THRESHOLD_MONTHS",
            value=str(int(threshold_months)),
            description="Months in arrears before SMS reminder is triggered",
            user=actor,
        )
    return {
        "standard_fee_lkr": str(get_standard_sandha_fee()),
        "arrears_threshold_months": get_arrears_threshold_months(),
    }


@transaction.atomic
def run_monthly_arrears_job(*, year: int | None = None, month: int | None = None, actor=None) -> dict:
    """1st-of-month Asia/Colombo job generating SandhaAssessment rows for all active households."""
    today = colombo_today()
    target_year = year or today.year
    target_month = month or today.month
    standard_fee = get_standard_sandha_fee()

    created_count = 0
    exempt_count = 0
    skipped_count = 0

    for hh in Household.objects.alive():
        if SandhaAssessment.objects.filter(household=hh, year=target_year, month=target_month).exists():
            skipped_count += 1
            continue
        fee = _effective_fee_for_household(hh, standard_fee)
        if fee == Decimal("0.00"):
            SandhaAssessment.objects.create(
                household=hh,
                year=target_year,
                month=target_month,
                amount_due=Decimal("0.00"),
                amount_paid=Decimal("0.00"),
                status=SandhaAssessment.Status.EXEMPT,
            )
            exempt_count += 1
        else:
            SandhaAssessment.objects.create(
                household=hh,
                year=target_year,
                month=target_month,
                amount_due=fee,
                amount_paid=Decimal("0.00"),
                status=SandhaAssessment.Status.UNPAID,
            )
            created_count += 1

    result = {
        "year": target_year,
        "month": target_month,
        "created_assessments": created_count,
        "exempt_assessments": exempt_count,
        "already_existed": skipped_count,
        "standard_fee_lkr": str(standard_fee),
    }
    log_audit(
        user=actor,
        action="SANDHA_ARREARS_JOB_RUN",
        entity_type="SandhaAssessment",
        entity_id=f"{target_year}-{target_month:02d}",
        new_value=result,
    )
    return result


@transaction.atomic
def record_sandha_payment(
    *,
    household: Household,
    payment_type: str,
    payment_method: str,
    periods: list[dict],
    actor,
    notes: str = "",
    payment_date=None,
    ip_address: str | None = None,
) -> SandhaPayment:
    """Record a Sandha payment (CURRENT, ADVANCE, or ARREARS) atomically with ledger credit."""
    if not periods:
        raise ValidationError("At least one month period must be specified.")
    if household.sandha_status == Household.SandhaStatus.EXEMPT or household.zakat_eligible:
        raise ValidationError("This household is exempt from Sandha contributions.")

    standard_fee = get_standard_sandha_fee()
    monthly_fee = _effective_fee_for_household(household, standard_fee)
    covered = []
    total_amount = Decimal("0.00")

    for entry in periods:
        yr = int(entry["year"])
        mo = int(entry["month"])
        if mo < 1 or mo > 12:
            raise ValidationError(f"Invalid month: {mo}")
        amt = Decimal(str(entry.get("amount") or monthly_fee)).quantize(Decimal("0.01"))
        if amt <= Decimal("0.00"):
            raise ValidationError(f"Payment amount for {yr}-{mo:02d} must be positive.")

        assessment, _ = SandhaAssessment.objects.select_for_update().get_or_create(
            household=household,
            year=yr,
            month=mo,
            defaults={
                "amount_due": monthly_fee,
                "amount_paid": Decimal("0.00"),
                "status": SandhaAssessment.Status.UNPAID,
            },
        )
        assessment.amount_paid = (assessment.amount_paid + amt).quantize(Decimal("0.01"))
        if assessment.amount_paid >= assessment.amount_due:
            assessment.status = SandhaAssessment.Status.PAID
        else:
            assessment.status = SandhaAssessment.Status.PARTIAL
        assessment.save(update_fields=["amount_paid", "status", "updated_at"])

        total_amount += amt
        covered.append({"year": yr, "month": mo, "amount": str(amt)})

    pay_date = payment_date or colombo_today()
    receipt_no = _next_receipt_no()
    sandha_fund = get_fund_by_code(FundCode.SANDHA)
    period_labels = ", ".join(f"{p['year']}-{p['month']:02d}" for p in covered)

    tx = record_fund_transaction(
        fund=sandha_fund,
        entry_type=FundTransaction.EntryType.CREDIT,
        amount=total_amount,
        source_module=FundTransaction.SourceModule.SANDHA,
        description=f"Sandha ({payment_type}) from {household.household_id} {household.head_name} [{period_labels}]",
        created_by=actor,
        transaction_date=pay_date,
        reference_no=receipt_no,
        category=f"SANDHA_{payment_type}",
        debit_account="SANDHA_CASH",
        credit_account="SANDHA_INCOME",
        ip_address=ip_address,
    )

    payment = SandhaPayment.objects.create(
        receipt_no=receipt_no,
        household=household,
        payment_type=payment_type,
        payment_method=payment_method,
        total_amount=total_amount,
        months_covered=covered,
        payment_date=pay_date,
        notes=notes,
        fund_transaction=tx,
        collected_by=actor,
    )

    log_audit(
        user=actor,
        action="SANDHA_PAYMENT_RECORDED",
        entity_type="SandhaPayment",
        entity_id=receipt_no,
        new_value={
            "household_id": household.household_id,
            "payment_type": payment_type,
            "total_amount": str(total_amount),
            "months_covered": covered,
            "tx_no": tx.tx_no,
        },
        ip_address=ip_address,
    )
    return payment


def get_arrears_defaulters(min_months: int | None = None) -> list[dict]:
    threshold = min_months if min_months is not None else get_arrears_threshold_months()
    results = []
    for hh in Household.objects.alive().exclude(sandha_status=Household.SandhaStatus.EXEMPT).filter(
        zakat_eligible=False
    ):
        unpaid_qs = hh.sandha_assessments.filter(
            is_deleted=False,
            status__in=[SandhaAssessment.Status.UNPAID, SandhaAssessment.Status.PARTIAL],
        ).order_by("year", "month")
        months_count = unpaid_qs.count()
        if months_count > threshold:
            total_due = sum((a.balance for a in unpaid_qs), Decimal("0.00"))
            results.append(
                {
                    "household_db_id": hh.id,
                    "household_id": hh.household_id,
                    "head_name": hh.head_name,
                    "phone": hh.phone,
                    "street_zone": hh.street_zone,
                    "preferred_language": hh.preferred_language,
                    "arrears_months": months_count,
                    "total_due": str(total_due.quantize(Decimal("0.01"))),
                    "unpaid_periods": [f"{a.year}-{a.month:02d}" for a in unpaid_qs],
                }
            )
    return results


@transaction.atomic
def send_trilingual_arrears_reminders(*, min_months: int | None = None, actor=None):
    threshold = min_months if min_months is not None else get_arrears_threshold_months()
    defaulters = get_arrears_defaulters(min_months=threshold)
    mosque_name = get_mosque_metadata()["name"]
    recipients = []
    for d in defaulters:
        lang = d["preferred_language"] if d["preferred_language"] in REMINDER_TEMPLATES else "EN"
        msg = REMINDER_TEMPLATES[lang].format(
            head_name=d["head_name"],
            hh_id=d["household_id"],
            months=d["arrears_months"],
            total_due=d["total_due"],
            mosque=mosque_name,
        )
        recipients.append(
            {
                "phone": d["phone"],
                "name": d["head_name"],
                "message": msg,
                "language": lang,
            }
        )
    batch = enqueue_bulk_sms(
        title=f"Sandha Arrears Reminder (>{threshold} months)",
        category="SANDHA_ARREARS",
        recipients=recipients,
        language="EN",
        actor=actor,
        reference_type="SandhaArrears",
        reference_id=f"GT_{threshold}M",
    )
    return batch


def build_thermal_receipt_payload(payment: SandhaPayment) -> dict:
    meta = get_mosque_metadata()
    return {
        "paper_width_mm": 80,
        "mosque": meta,
        "receipt_no": payment.receipt_no,
        "tx_no": payment.fund_transaction.tx_no,
        "payment_date": str(payment.payment_date),
        "printed_at_colombo": colombo_now().strftime("%Y-%m-%d %H:%M:%S"),
        "household_id": payment.household.household_id,
        "head_name": payment.household.head_name,
        "street_zone": payment.household.street_zone,
        "payment_type": payment.get_payment_type_display(),
        "payment_method": payment.get_payment_method_display(),
        "months_covered": payment.months_covered,
        "total_amount": str(payment.total_amount),
        "collected_by": payment.collected_by.get_full_name() or payment.collected_by.username,
        "notes": payment.notes,
    }
