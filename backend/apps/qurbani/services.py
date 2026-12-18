from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.households.models import Household, Member
from apps.ops.services import log_audit
from apps.qurbani.models import QurbaniAllocation, QurbaniCampaign, QurbaniDonorAnimal


def compute_qurbani_share(living_members: int, zakat_eligible: bool) -> dict:
    """MMWS Qurbani Allocation Rule:
    - 0 living members -> 0.0 kg (excluded)
    - 1-3 living members -> 1.0 kg
    - 4-6 living members -> 1.5 kg
    - 7+ living members  -> 2.0 kg
    - Zakat-eligible     -> +0.5 kg bonus
    """
    if living_members <= 0:
        return {
            "base_weight_kg": Decimal("0.00"),
            "bonus_weight_kg": Decimal("0.00"),
            "allocated_weight_kg": Decimal("0.00"),
            "zakat_bonus_applied": False,
        }
    if living_members <= 3:
        base = Decimal("1.00")
    elif living_members <= 6:
        base = Decimal("1.50")
    else:
        base = Decimal("2.00")
    bonus = Decimal("0.50") if zakat_eligible else Decimal("0.00")
    return {
        "base_weight_kg": base,
        "bonus_weight_kg": bonus,
        "allocated_weight_kg": (base + bonus).quantize(Decimal("0.01")),
        "zakat_bonus_applied": zakat_eligible,
    }


def _total_donor_estimated_stock(campaign: QurbaniCampaign) -> Decimal:
    agg = campaign.donors.filter(is_deleted=False).aggregate(total=Sum("estimated_meat_kg"))
    return (agg["total"] or Decimal("0.00")).quantize(Decimal("0.01"))


def preview_stock_reconciliation(campaign: QurbaniCampaign) -> dict:
    """Compute live allocation preview & stock balance WITHOUT locking the campaign."""
    households = (
        Household.objects.alive()
        .annotate(
            living_count=Count(
                "members",
                filter=Q(members__is_deleted=False, members__living_status=Member.LivingStatus.ALIVE),
            )
        )
        .order_by("household_id")
    )

    rows = []
    total_required = Decimal("0.00")
    tier_counts = {"1_to_3": 0, "4_to_6": 0, "7_plus": 0, "zakat_bonus_households": 0}

    for hh in households:
        if hh.living_count <= 0:
            continue
        calc = compute_qurbani_share(hh.living_count, hh.zakat_eligible)
        total_required += calc["allocated_weight_kg"]
        if hh.living_count <= 3:
            tier_counts["1_to_3"] += 1
        elif hh.living_count <= 6:
            tier_counts["4_to_6"] += 1
        else:
            tier_counts["7_plus"] += 1
        if calc["zakat_bonus_applied"]:
            tier_counts["zakat_bonus_households"] += 1
        rows.append(
            {
                "household_id": hh.household_id,
                "head_name": hh.head_name,
                "street_zone": hh.street_zone,
                "living_members": hh.living_count,
                "zakat_eligible": hh.zakat_eligible,
                "base_weight_kg": str(calc["base_weight_kg"]),
                "bonus_weight_kg": str(calc["bonus_weight_kg"]),
                "allocated_weight_kg": str(calc["allocated_weight_kg"]),
            }
        )

    donor_stock = _total_donor_estimated_stock(campaign)
    available_stock = (
        campaign.total_meat_stock_kg if campaign.total_meat_stock_kg > Decimal("0.00") else donor_stock
    )
    surplus_or_deficit = (available_stock - total_required).quantize(Decimal("0.01"))

    return {
        "campaign_id": campaign.id,
        "campaign_name": campaign.name,
        "status": campaign.status,
        "eligible_households": len(rows),
        "tier_breakdown": tier_counts,
        "donor_estimated_stock_kg": str(donor_stock),
        "configured_stock_kg": str(campaign.total_meat_stock_kg),
        "available_stock_kg": str(available_stock),
        "total_required_kg": str(total_required.quantize(Decimal("0.01"))),
        "surplus_or_deficit_kg": str(surplus_or_deficit),
        "has_sufficient_stock": surplus_or_deficit >= Decimal("0.00"),
        "preview_rows": rows,
    }


@transaction.atomic
def lock_campaign_allocations(
    *, campaign: QurbaniCampaign, actor, allow_deficit: bool = False, ip_address: str | None = None
) -> dict:
    if campaign.status != QurbaniCampaign.Status.DRAFT:
        raise ValidationError(f"Campaign is already {campaign.status} and cannot be re-locked.")

    preview = preview_stock_reconciliation(campaign)
    if not preview["has_sufficient_stock"] and not allow_deficit:
        raise ValidationError(
            f"Insufficient meat stock: available {preview['available_stock_kg']} kg, "
            f"required {preview['total_required_kg']} kg."
        )

    # Refresh draft allocations cleanly inside transaction
    QurbaniAllocation.objects.filter(campaign=campaign).delete()
    households = (
        Household.objects.alive()
        .annotate(
            living_count=Count(
                "members",
                filter=Q(members__is_deleted=False, members__living_status=Member.LivingStatus.ALIVE),
            )
        )
        .order_by("household_id")
    )

    allocs = []
    for hh in households:
        if hh.living_count <= 0:
            continue
        calc = compute_qurbani_share(hh.living_count, hh.zakat_eligible)
        allocs.append(
            QurbaniAllocation(
                campaign=campaign,
                household=hh,
                living_members_snapshot=hh.living_count,
                zakat_bonus_applied=calc["zakat_bonus_applied"],
                base_weight_kg=calc["base_weight_kg"],
                bonus_weight_kg=calc["bonus_weight_kg"],
                allocated_weight_kg=calc["allocated_weight_kg"],
            )
        )
    QurbaniAllocation.objects.bulk_create(allocs)

    if campaign.total_meat_stock_kg == Decimal("0.00"):
        campaign.total_meat_stock_kg = Decimal(preview["available_stock_kg"])
    campaign.status = QurbaniCampaign.Status.LOCKED
    campaign.locked_at = timezone.now()
    campaign.locked_by = actor
    campaign.save(update_fields=["total_meat_stock_kg", "status", "locked_at", "locked_by", "updated_at"])

    log_audit(
        user=actor,
        action="QURBANI_CAMPAIGN_LOCKED",
        entity_type="QurbaniCampaign",
        entity_id=campaign.id,
        new_value={
            "name": campaign.name,
            "allocations_created": len(allocs),
            "available_stock_kg": preview["available_stock_kg"],
            "total_required_kg": preview["total_required_kg"],
        },
        ip_address=ip_address,
    )
    return {
        "campaign_id": campaign.id,
        "status": campaign.status,
        "allocations_created": len(allocs),
        "total_required_kg": preview["total_required_kg"],
        "available_stock_kg": preview["available_stock_kg"],
    }


def parse_household_qr_payload(qr_payload: str) -> str:
    raw = (qr_payload or "").strip()
    if raw.upper().startswith("MMWS:HH:"):
        return raw.split(":", 2)[2].strip().upper()
    return raw.upper()


@transaction.atomic
def claim_qurbani_parcel(
    *,
    campaign: QurbaniCampaign,
    qr_payload: str,
    actor,
    idempotency_key: str = "",
    ip_address: str | None = None,
) -> tuple[dict, bool]:
    """Atomic, idempotent QR claim endpoint preventing duplicate parcel collection.
    Returns (response_payload, is_newly_claimed).
    """
    if campaign.status not in (QurbaniCampaign.Status.LOCKED, QurbaniCampaign.Status.COMPLETED):
        raise ValidationError("Campaign allocations must be locked before claiming parcels.")

    household_code = parse_household_qr_payload(qr_payload)
    household = Household.objects.alive().filter(household_id=household_code).first()
    if not household:
        raise ValidationError(f"Household '{household_code}' not found.")

    try:
        allocation = (
            QurbaniAllocation.objects.select_for_update()
            .select_related("household", "claimed_by")
            .get(campaign=campaign, household=household)
        )
    except QurbaniAllocation.DoesNotExist:
        raise ValidationError(f"No Qurbani allocation exists for household {household_code} in this campaign.")

    if allocation.is_claimed:
        return (
            {
                "already_claimed": True,
                "status": "ALREADY_CLAIMED",
                "message": f"Parcel already claimed by {household.household_id} ({household.head_name}).",
                "household_id": household.household_id,
                "head_name": household.head_name,
                "allocated_weight_kg": str(allocation.allocated_weight_kg),
                "claimed_at": allocation.claimed_at.isoformat() if allocation.claimed_at else None,
                "claimed_by": allocation.claimed_by.username if allocation.claimed_by else None,
            },
            False,
        )

    allocation.is_claimed = True
    allocation.claimed_at = timezone.now()
    allocation.claimed_by = actor
    allocation.claim_key = idempotency_key or f"{campaign.id}:{household.household_id}"
    try:
        allocation.save(update_fields=["is_claimed", "claimed_at", "claimed_by", "claim_key", "updated_at"])
    except IntegrityError:
        allocation.refresh_from_db()
        return (
            {
                "already_claimed": True,
                "status": "ALREADY_CLAIMED",
                "message": f"Parcel already claimed by {household.household_id}.",
                "household_id": household.household_id,
                "head_name": household.head_name,
                "allocated_weight_kg": str(allocation.allocated_weight_kg),
                "claimed_at": allocation.claimed_at.isoformat() if allocation.claimed_at else None,
            },
            False,
        )

    log_audit(
        user=actor,
        action="QURBANI_PARCEL_CLAIMED",
        entity_type="QurbaniAllocation",
        entity_id=f"{campaign.id}:{household.household_id}",
        new_value={
            "household_id": household.household_id,
            "head_name": household.head_name,
            "allocated_weight_kg": str(allocation.allocated_weight_kg),
            "zakat_bonus_applied": allocation.zakat_bonus_applied,
        },
        ip_address=ip_address,
    )
    return (
        {
            "already_claimed": False,
            "status": "CLAIMED",
            "message": f"Parcel verified & handed over to {household.head_name} ({allocation.allocated_weight_kg} kg).",
            "household_id": household.household_id,
            "head_name": household.head_name,
            "street_zone": household.street_zone,
            "living_members_snapshot": allocation.living_members_snapshot,
            "zakat_bonus_applied": allocation.zakat_bonus_applied,
            "allocated_weight_kg": str(allocation.allocated_weight_kg),
            "claimed_at": allocation.claimed_at.isoformat(),
            "claimed_by": actor.username,
        },
        True,
    )
