import io
import re
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from apps.households.models import Certificate, Household, Member, normalize_nic, validate_nic
from apps.ops.services import log_audit
from apps.ops.utils import colombo_today, generate_qr_png_bytes, get_mosque_metadata


def _next_household_id() -> str:
    last = Household.all_objects.order_by("-id").values_list("household_id", flat=True).first()
    if not last:
        return "MSJ-0001"
    match = re.search(r"(\d+)$", last)
    seq = int(match.group(1)) + 1 if match else Household.all_objects.count() + 1
    while Household.all_objects.filter(household_id=f"MSJ-{seq:04d}").exists():
        seq += 1
    return f"MSJ-{seq:04d}"


def _next_certificate_no(cert_type: str) -> str:
    year = colombo_today().year
    prefix_map = {
        Certificate.CertificateType.NIKAH_CLEARANCE: "NK",
        Certificate.CertificateType.NO_OBJECTION: "NOC",
        Certificate.CertificateType.RESIDENCE: "RES",
        Certificate.CertificateType.CHARACTER: "CHR",
    }
    prefix = prefix_map.get(cert_type, "CRT")
    count = Certificate.all_objects.filter(certificate_no__startswith=f"MMWS-{prefix}-{year}-").count() + 1
    while Certificate.all_objects.filter(certificate_no=f"MMWS-{prefix}-{year}-{count:04d}").exists():
        count += 1
    return f"MMWS-{prefix}-{year}-{count:04d}"


@transaction.atomic
def create_household(*, data: dict, actor=None, ip_address: str | None = None) -> Household:
    # Security: only SUPER_ADMIN can set zakat_eligible directly
    zakat_eligible = bool(data.pop("zakat_eligible", False))
    if zakat_eligible and not (actor and actor.is_super_admin):
        zakat_eligible = False

    household_id = _next_household_id()
    qr_payload = f"MMWS:HH:{household_id}"
    household = Household(
        household_id=household_id,
        qr_payload=qr_payload,
        zakat_eligible=zakat_eligible,
        zakat_approved_by=actor if zakat_eligible else None,
        zakat_approved_at=timezone.now() if zakat_eligible else None,
        **data,
    )
    if household.sandha_status == Household.SandhaStatus.CUSTOM and (
        household.custom_sandha_fee is None or household.custom_sandha_fee <= Decimal("0.00")
    ):
        raise ValidationError("Custom Sandha fee must be greater than zero.")
    household.save()

    log_audit(
        user=actor,
        action="HOUSEHOLD_CREATED",
        entity_type="Household",
        entity_id=household.household_id,
        new_value={
            "household_id": household.household_id,
            "head_name": household.head_name,
            "street_zone": household.street_zone,
            "phone": household.phone,
            "zakat_eligible": household.zakat_eligible,
            "sandha_status": household.sandha_status,
        },
        ip_address=ip_address,
    )
    return household


@transaction.atomic
def update_household(*, household: Household, data: dict, actor=None, ip_address: str | None = None) -> Household:
    old_val = {
        "head_name": household.head_name,
        "address": household.address,
        "street_zone": household.street_zone,
        "phone": household.phone,
        "preferred_language": household.preferred_language,
        "sandha_status": household.sandha_status,
        "custom_sandha_fee": str(household.custom_sandha_fee) if household.custom_sandha_fee is not None else None,
    }
    # Ignore zakat_eligible here; must go through explicit SUPER_ADMIN approval service
    data.pop("zakat_eligible", None)
    for field, value in data.items():
        setattr(household, field, value)
    if household.sandha_status == Household.SandhaStatus.CUSTOM and (
        household.custom_sandha_fee is None or household.custom_sandha_fee <= Decimal("0.00")
    ):
        raise ValidationError("Custom Sandha fee must be greater than zero.")
    household.save()
    log_audit(
        user=actor,
        action="HOUSEHOLD_UPDATED",
        entity_type="Household",
        entity_id=household.household_id,
        old_value=old_val,
        new_value={
            "head_name": household.head_name,
            "address": household.address,
            "street_zone": household.street_zone,
            "phone": household.phone,
            "preferred_language": household.preferred_language,
            "sandha_status": household.sandha_status,
            "custom_sandha_fee": str(household.custom_sandha_fee) if household.custom_sandha_fee is not None else None,
        },
        ip_address=ip_address,
    )
    return household


@transaction.atomic
def approve_zakat_eligibility(
    *, household: Household, eligible: bool, actor, ip_address: str | None = None
) -> Household:
    old_val = {"zakat_eligible": household.zakat_eligible}
    household.zakat_eligible = eligible
    household.zakat_approved_by = actor if eligible else None
    household.zakat_approved_at = timezone.now() if eligible else None
    if eligible:
        household.sandha_status = Household.SandhaStatus.EXEMPT
    household.save()
    log_audit(
        user=actor,
        action="ZAKAT_ELIGIBILITY_UPDATED",
        entity_type="Household",
        entity_id=household.household_id,
        old_value=old_val,
        new_value={
            "zakat_eligible": household.zakat_eligible,
            "sandha_status": household.sandha_status,
            "approved_by": actor.username,
        },
        ip_address=ip_address,
    )
    return household


@transaction.atomic
def create_member(*, data: dict, actor=None, ip_address: str | None = None) -> Member:
    raw_nic = data.get("nic")
    if raw_nic:
        data["nic"] = validate_nic(raw_nic)
        if Member.objects.filter(is_deleted=False, nic=data["nic"]).exists():
            raise ValidationError(f"A member with NIC {data['nic']} already exists.")
    else:
        data["nic"] = None

    member = Member(**data)
    member.full_clean()
    member.save()
    log_audit(
        user=actor,
        action="MEMBER_CREATED",
        entity_type="Member",
        entity_id=member.pk,
        new_value={
            "household_id": member.household.household_id,
            "full_name": member.full_name,
            "nic": member.nic,
            "relationship": member.relationship,
            "living_status": member.living_status,
        },
        ip_address=ip_address,
    )
    return member


@transaction.atomic
def update_member(*, member: Member, data: dict, actor=None, ip_address: str | None = None) -> Member:
    old_val = {
        "full_name": member.full_name,
        "nic": member.nic,
        "blood_group": member.blood_group,
        "relationship": member.relationship,
        "living_status": member.living_status,
    }
    if "nic" in data:
        raw_nic = data.get("nic")
        if raw_nic:
            norm = normalize_nic(raw_nic)
            validate_nic(norm)
            if Member.objects.filter(is_deleted=False, nic=norm).exclude(pk=member.pk).exists():
                raise ValidationError(f"A member with NIC {norm} already exists.")
            data["nic"] = norm
        else:
            data["nic"] = None

    for field, value in data.items():
        setattr(member, field, value)
    member.full_clean()
    member.save()
    log_audit(
        user=actor,
        action="MEMBER_UPDATED",
        entity_type="Member",
        entity_id=member.pk,
        old_value=old_val,
        new_value={
            "full_name": member.full_name,
            "nic": member.nic,
            "blood_group": member.blood_group,
            "relationship": member.relationship,
            "living_status": member.living_status,
        },
        ip_address=ip_address,
    )
    return member


@transaction.atomic
def issue_certificate(
    *,
    certificate_type: str,
    member: Member,
    purpose: str = "",
    remarks: str = "",
    actor,
    ip_address: str | None = None,
) -> Certificate:
    cert_no = _next_certificate_no(certificate_type)
    qr_payload = f"MMWS:CERT:{cert_no}"
    cert = Certificate.objects.create(
        certificate_no=cert_no,
        certificate_type=certificate_type,
        household=member.household,
        member=member,
        purpose=purpose,
        remarks=remarks,
        issued_date=colombo_today(),
        issued_by=actor,
        qr_payload=qr_payload,
    )
    log_audit(
        user=actor,
        action="CERTIFICATE_ISSUED",
        entity_type="Certificate",
        entity_id=cert.certificate_no,
        new_value={
            "certificate_type": cert.certificate_type,
            "household_id": cert.household.household_id,
            "member_name": member.full_name,
            "issued_date": str(cert.issued_date),
        },
        ip_address=ip_address,
    )
    return cert


def render_certificate_pdf(cert: Certificate) -> bytes:
    """Render an official A4 letterhead certificate PDF with embedded QR verification code."""
    meta = get_mosque_metadata()
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    # Outer double border
    pdf.setStrokeColor(colors.HexColor("#065f46"))
    pdf.setLineWidth(2)
    pdf.rect(14 * mm, 14 * mm, width - 28 * mm, height - 28 * mm)
    pdf.setLineWidth(0.6)
    pdf.rect(16 * mm, 16 * mm, width - 32 * mm, height - 32 * mm)

    # Header band
    pdf.setFillColor(colors.HexColor("#065f46"))
    pdf.rect(16 * mm, height - 48 * mm, width - 32 * mm, 32 * mm, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawCentredString(width / 2, height - 28 * mm, meta["name"].upper())
    pdf.setFont("Helvetica", 9.5)
    pdf.drawCentredString(width / 2, height - 35 * mm, meta["address"])
    pdf.drawCentredString(
        width / 2,
        height - 41 * mm,
        f"Reg: {meta['reg_no']}   |   Tel: {meta['phone']}   |   Email: {meta['email']}",
    )

    # Ref & Date
    pdf.setFillColor(colors.HexColor("#111827"))
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(24 * mm, height - 60 * mm, f"Ref No: {cert.certificate_no}")
    pdf.drawRightString(width - 24 * mm, height - 60 * mm, f"Date: {cert.issued_date.strftime('%d %B %Y')}")

    # Title
    pdf.setFillColor(colors.HexColor("#065f46"))
    pdf.setFont("Helvetica-Bold", 16)
    title = cert.get_certificate_type_display().upper()
    pdf.drawCentredString(width / 2, height - 78 * mm, title)
    pdf.setLineWidth(1)
    pdf.setStrokeColor(colors.HexColor("#065f46"))
    pdf.line(55 * mm, height - 81 * mm, width - 55 * mm, height - 81 * mm)

    # Body text based on certificate type
    member = cert.member
    hh = cert.household
    nic_display = member.nic or "Not Registered"

    bodies = {
        Certificate.CertificateType.NIKAH_CLEARANCE: [
            f"This is to certify that {member.full_name} (NIC: {nic_display}),",
            f"residing at {hh.address} (Household ID: {hh.household_id}), is a registered",
            f"member of the Mahalla of {meta['name']}.",
            "",
            "Based on the official records maintained by this Masjid, there is no known",
            "impediment or objection to the solemnization of Nikah for the above-named",
            "individual in accordance with Islamic Shariah and Sri Lankan Muslim Marriage laws.",
        ],
        Certificate.CertificateType.NO_OBJECTION: [
            f"This is to confirm that {meta['name']} has no objection regarding",
            f"{member.full_name} (NIC: {nic_display}), registered under Household",
            f"{hh.household_id} at {hh.address}.",
            "",
            f"Purpose: {cert.purpose or 'Official requirement as requested by the applicant.'}",
        ],
        Certificate.CertificateType.RESIDENCE: [
            f"This is to certify that {member.full_name} (NIC: {nic_display})",
            f"is a bona fide resident of the {hh.street_zone} area within the Mahalla",
            f"of {meta['name']}, residing at:",
            "",
            f"    {hh.address}",
            f"    Household Registration ID: {hh.household_id}",
        ],
        Certificate.CertificateType.CHARACTER: [
            f"This is to certify that {member.full_name} (NIC: {nic_display}),",
            f"of {hh.address} (Household ID: {hh.household_id}), is known to this",
            f"Masjid Committee as a member of the Mahalla in good standing.",
            "",
            "To the best of our knowledge and official records, the applicant bears good",
            "moral character and has not been involved in any conduct detrimental to the",
            "peace and harmony of the community.",
        ],
    }

    y = height - 102 * mm
    pdf.setFillColor(colors.HexColor("#1f2937"))
    pdf.setFont("Helvetica", 11.5)
    for line in bodies.get(cert.certificate_type, []):
        pdf.drawString(26 * mm, y, line)
        y -= 7.5 * mm

    if cert.purpose and cert.certificate_type != Certificate.CertificateType.NO_OBJECTION:
        y -= 4 * mm
        pdf.setFont("Helvetica-Bold", 10.5)
        pdf.drawString(26 * mm, y, f"Issued for: {cert.purpose}")
        y -= 8 * mm

    if cert.remarks:
        y -= 2 * mm
        pdf.setFont("Helvetica-Oblique", 10)
        pdf.drawString(26 * mm, y, f"Remarks: {cert.remarks}")
        y -= 8 * mm

    # Verification details box + QR code
    qr_bytes = generate_qr_png_bytes(cert.qr_payload, box_size=5, border=1)
    qr_img = ImageReader(io.BytesIO(qr_bytes))
    pdf.drawImage(qr_img, 26 * mm, 38 * mm, width=32 * mm, height=32 * mm, preserveAspectRatio=True)

    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.setFillColor(colors.HexColor("#065f46"))
    pdf.drawString(62 * mm, 62 * mm, "SCAN TO VERIFY AUTHENTICITY")
    pdf.setFont("Helvetica", 8)
    pdf.setFillColor(colors.HexColor("#374151"))
    pdf.drawString(62 * mm, 56 * mm, f"Certificate ID: {cert.certificate_no}")
    pdf.drawString(62 * mm, 50 * mm, f"Verification Payload: {cert.qr_payload}")
    pdf.drawString(62 * mm, 44 * mm, f"Issued By: {cert.issued_by.get_full_name() or cert.issued_by.username}")

    # Signatures
    pdf.setStrokeColor(colors.HexColor("#374151"))
    pdf.line(width - 78 * mm, 52 * mm, width - 26 * mm, 52 * mm)
    pdf.setFont("Helvetica-Bold", 9.5)
    pdf.setFillColor(colors.HexColor("#111827"))
    pdf.drawCentredString(width - 52 * mm, 46 * mm, "Authorized Signatory")
    pdf.setFont("Helvetica", 8.5)
    pdf.drawCentredString(width - 52 * mm, 41 * mm, "President / Secretary, Trustee Board")

    # Footer
    pdf.setFont("Helvetica", 7.5)
    pdf.setFillColor(colors.HexColor("#6b7280"))
    pdf.drawCentredString(
        width / 2,
        21 * mm,
        f"System-generated official document from {meta['name']} (MMWS) — Valid only with Masjid seal & signature.",
    )

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()
