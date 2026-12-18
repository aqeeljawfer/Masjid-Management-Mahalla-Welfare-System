from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.accounting.models import FundCode, FundTransaction
from apps.accounting.services import get_fund_by_code, record_fund_transaction
from apps.households.models import Household, Member
from apps.janaza.models import JanazaRecord
from apps.ops.services import log_audit
from apps.ops.utils import colombo_today, get_mosque_metadata
from apps.sms_center.services import enqueue_bulk_sms

JANAZA_SMS_TEMPLATES = {
    "EN": (
        "Inna lillahi wa inna ilaihi raji'un. Janaza announcement: {name} "
        "({hh_id}, {zone}) passed away on {dod}. Prayer: {prayer}. Burial: {burial} (Plot {plot}). — {mosque}"
    ),
    "SI": (
        "ඉන්නා ලිල්ලාහි වඉන්නා ඉලෛහි රාජිඌන්. ජනාසා දැනුම්දීම: {name} "
        "({zone}) {dod} දින අභාවප්‍රාප්ත විය. යාඥාව: {prayer}. භූමදානය: {burial} ({plot}). — {mosque}"
    ),
    "TA": (
        "இன்னா லில்லாஹி வ இன்னா இலைஹி ராஜிஊன். ஜனாஸா அறிவிப்பு: {name} "
        "({zone}) {dod} அன்று வபாத்தானார். தொழுகை: {prayer}. அடக்கம்: {burial} ({plot}). — {mosque}"
    ),
}


def _next_case_no() -> str:
    year = colombo_today().year
    prefix = f"JNZ-{year}-"
    seq = JanazaRecord.all_objects.filter(case_no__startswith=prefix).count() + 1
    while JanazaRecord.all_objects.filter(case_no=f"{prefix}{seq:04d}").exists():
        seq += 1
    return f"{prefix}{seq:04d}"


@transaction.atomic
def record_janaza(*, member: Member, data: dict, actor, ip_address: str | None = None) -> JanazaRecord:
    """Atomically record a Janaza, mark the member DECEASED (excluding from future Qurbani headcounts),
    and optionally post a welfare payout to the chosen segregated fund."""
    if member.living_status == Member.LivingStatus.DECEASED or hasattr(member, "janaza_record"):
        raise ValidationError(f"Member {member.full_name} is already marked DECEASED.")

    date_of_death = data["date_of_death"]
    payout_amount = Decimal(str(data.get("welfare_payout_amount") or "0.00")).quantize(Decimal("0.01"))
    welfare_fund_code = data.get("welfare_fund_code") or FundCode.SADAKAH
    case_no = _next_case_no()

    # 1. Atomically mark member DECEASED (excludes from future Qurbani counts automatically)
    old_member_status = {"living_status": member.living_status, "deceased_date": str(member.deceased_date)}
    member.living_status = Member.LivingStatus.DECEASED
    member.deceased_date = date_of_death
    member.save(update_fields=["living_status", "deceased_date", "updated_at"])

    # 2. Optional welfare payout from a single isolated fund
    welfare_tx = None
    if payout_amount > Decimal("0.00"):
        fund = get_fund_by_code(welfare_fund_code)
        welfare_tx = record_fund_transaction(
            fund=fund,
            entry_type=FundTransaction.EntryType.DEBIT,
            amount=payout_amount,
            source_module=FundTransaction.SourceModule.JANAZA,
            description=f"Janaza welfare payout for {member.full_name} ({case_no})",
            created_by=actor,
            transaction_date=date_of_death,
            reference_no=case_no,
            category="JANAZA_WELFARE",
            ip_address=ip_address,
        )

    record = JanazaRecord.objects.create(
        case_no=case_no,
        member=member,
        household=member.household,
        date_of_death=date_of_death,
        time_of_death=data.get("time_of_death"),
        janaza_prayer_time=data.get("janaza_prayer_time"),
        prayer_location=data.get("prayer_location", ""),
        burial_ground=data.get("burial_ground", "Mahalla Burial Ground"),
        burial_plot_no=data.get("burial_plot_no", ""),
        cause_of_death=data.get("cause_of_death", ""),
        next_of_kin_name=data.get("next_of_kin_name", ""),
        next_of_kin_phone=data.get("next_of_kin_phone", ""),
        welfare_payout_amount=payout_amount,
        welfare_fund_code=welfare_fund_code,
        welfare_transaction=welfare_tx,
        notes=data.get("notes", ""),
        recorded_by=actor,
    )

    log_audit(
        user=actor,
        action="JANAZA_RECORDED",
        entity_type="JanazaRecord",
        entity_id=record.case_no,
        old_value=old_member_status,
        new_value={
            "member_id": member.pk,
            "member_name": member.full_name,
            "living_status": member.living_status,
            "household_id": member.household.household_id,
            "date_of_death": str(date_of_death),
            "burial_plot_no": record.burial_plot_no,
            "welfare_payout_amount": str(payout_amount),
            "welfare_fund_code": welfare_fund_code,
        },
        ip_address=ip_address,
    )
    return record


@transaction.atomic
def broadcast_janaza_sms(*, record: JanazaRecord, actor, ip_address: str | None = None):
    """One-click SMS broadcast to all active households in each household's preferred language."""
    meta = get_mosque_metadata()
    prayer_str = (
        record.janaza_prayer_time.strftime("%Y-%m-%d %H:%M")
        if record.janaza_prayer_time
        else "To be announced"
    )
    if record.prayer_location:
        prayer_str = f"{prayer_str} at {record.prayer_location}"

    households = Household.objects.alive().exclude(phone="")
    recipients = []
    for hh in households:
        lang = hh.preferred_language if hh.preferred_language in JANAZA_SMS_TEMPLATES else "EN"
        msg = JANAZA_SMS_TEMPLATES[lang].format(
            name=record.member.full_name,
            hh_id=record.household.household_id,
            zone=record.household.street_zone,
            dod=str(record.date_of_death),
            prayer=prayer_str,
            burial=record.burial_ground,
            plot=record.burial_plot_no or "TBD",
            mosque=meta["name"],
        )
        recipients.append(
            {
                "phone": hh.phone,
                "name": hh.head_name,
                "message": msg,
                "language": lang,
            }
        )

    batch = enqueue_bulk_sms(
        title=f"Janaza Broadcast: {record.member.full_name} ({record.case_no})",
        category="JANAZA",
        recipients=recipients,
        language="EN",
        actor=actor,
        reference_type="JanazaRecord",
        reference_id=record.case_no,
    )
    record.sms_batch = batch
    record.save(update_fields=["sms_batch", "updated_at"])

    log_audit(
        user=actor,
        action="JANAZA_SMS_BROADCAST",
        entity_type="JanazaRecord",
        entity_id=record.case_no,
        new_value={"batch_no": batch.batch_no, "recipient_count": batch.total_count},
        ip_address=ip_address,
    )
    return batch
