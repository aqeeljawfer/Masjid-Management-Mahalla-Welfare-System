import re
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.ops.models import BaseModel

NIC_PATTERN = re.compile(r"^(\d{9}[vVxX]|\d{12})$")


def normalize_nic(raw: str) -> str:
    return re.sub(r"[\s-]+", "", (raw or "")).upper()


def validate_nic(raw: str) -> str:
    normalized = normalize_nic(raw)
    if normalized and not NIC_PATTERN.match(normalized):
        raise ValidationError("NIC must be 9 digits followed by V/X or exactly 12 digits.")
    return normalized


class Household(BaseModel):
    class PreferredLanguage(models.TextChoices):
        EN = "EN", "English"
        SI = "SI", "Sinhala"
        TA = "TA", "Tamil"

    class SandhaStatus(models.TextChoices):
        STANDARD = "STANDARD", "Standard Fee"
        CUSTOM = "CUSTOM", "Custom Donor Fee"
        EXEMPT = "EXEMPT", "Zakat / Exempt"

    household_id = models.CharField(max_length=20, unique=True, db_index=True)
    head_name = models.CharField(max_length=150, db_index=True)
    address = models.TextField()
    street_zone = models.CharField(max_length=120, db_index=True)
    phone = models.CharField(max_length=24, db_index=True)
    whatsapp_phone = models.CharField(max_length=24, blank=True, default="")
    preferred_language = models.CharField(
        max_length=2,
        choices=PreferredLanguage.choices,
        default=PreferredLanguage.EN,
    )
    zakat_eligible = models.BooleanField(default=False, db_index=True)
    zakat_approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="zakat_approved_households",
    )
    zakat_approved_at = models.DateTimeField(null=True, blank=True)
    sandha_status = models.CharField(
        max_length=12,
        choices=SandhaStatus.choices,
        default=SandhaStatus.STANDARD,
        db_index=True,
    )
    custom_sandha_fee = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    qr_payload = models.CharField(max_length=120, unique=True, db_index=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "households_household"
        ordering = ["household_id"]

    @property
    def effective_monthly_fee(self) -> Decimal:
        if self.sandha_status == self.SandhaStatus.EXEMPT:
            return Decimal("0.00")
        if self.sandha_status == self.SandhaStatus.CUSTOM and self.custom_sandha_fee is not None:
            return self.custom_sandha_fee
        return Decimal(str(settings.SANDHA_STANDARD_FEE_LKR))

    def living_member_count(self) -> int:
        return self.members.filter(is_deleted=False, living_status=Member.LivingStatus.ALIVE).count()

    def __str__(self) -> str:
        return f"{self.household_id} - {self.head_name}"


class Member(BaseModel):
    class Relationship(models.TextChoices):
        HEAD = "HEAD", "Head of Household"
        SPOUSE = "SPOUSE", "Spouse"
        SON = "SON", "Son"
        DAUGHTER = "DAUGHTER", "Daughter"
        PARENT = "PARENT", "Parent"
        SIBLING = "SIBLING", "Sibling"
        DEPENDENT = "DEPENDENT", "Dependent"
        OTHER = "OTHER", "Other"

    class Gender(models.TextChoices):
        MALE = "MALE", "Male"
        FEMALE = "FEMALE", "Female"

    class LivingStatus(models.TextChoices):
        ALIVE = "ALIVE", "Alive"
        DECEASED = "DECEASED", "Deceased"

    class BloodGroup(models.TextChoices):
        A_POS = "A+", "A+"
        A_NEG = "A-", "A-"
        B_POS = "B+", "B+"
        B_NEG = "B-", "B-"
        AB_POS = "AB+", "AB+"
        AB_NEG = "AB-", "AB-"
        O_POS = "O+", "O+"
        O_NEG = "O-", "O-"
        UNKNOWN = "UNKNOWN", "Unknown"

    household = models.ForeignKey(
        Household,
        on_delete=models.PROTECT,
        related_name="members",
    )
    full_name = models.CharField(max_length=150, db_index=True)
    nic = models.CharField(max_length=16, null=True, blank=True, db_index=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=10, choices=Gender.choices, default=Gender.MALE)
    relationship = models.CharField(
        max_length=16,
        choices=Relationship.choices,
        default=Relationship.DEPENDENT,
    )
    phone = models.CharField(max_length=24, blank=True, default="")
    blood_group = models.CharField(
        max_length=10,
        choices=BloodGroup.choices,
        default=BloodGroup.UNKNOWN,
    )
    occupation = models.CharField(max_length=120, blank=True, default="")
    living_status = models.CharField(
        max_length=12,
        choices=LivingStatus.choices,
        default=LivingStatus.ALIVE,
        db_index=True,
    )
    deceased_date = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "households_member"
        ordering = ["household__household_id", "full_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["nic"],
                condition=Q(is_deleted=False) & Q(nic__isnull=False) & ~Q(nic=""),
                name="unique_active_member_nic",
            )
        ]

    def clean(self) -> None:
        if self.nic:
            self.nic = validate_nic(self.nic)
        else:
            self.nic = None

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.full_name} ({self.household.household_id})"


class Certificate(BaseModel):
    class CertificateType(models.TextChoices):
        NIKAH_CLEARANCE = "NIKAH_CLEARANCE", "Nikah Clearance Certificate"
        NO_OBJECTION = "NO_OBJECTION", "No Objection Certificate"
        RESIDENCE = "RESIDENCE", "Residence Verification Certificate"
        CHARACTER = "CHARACTER", "Character Certificate"

    certificate_no = models.CharField(max_length=40, unique=True, db_index=True)
    certificate_type = models.CharField(max_length=24, choices=CertificateType.choices)
    household = models.ForeignKey(
        Household,
        on_delete=models.PROTECT,
        related_name="certificates",
    )
    member = models.ForeignKey(
        Member,
        on_delete=models.PROTECT,
        related_name="certificates",
    )
    purpose = models.CharField(max_length=255, blank=True, default="")
    remarks = models.TextField(blank=True, default="")
    issued_date = models.DateField()
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="issued_certificates",
    )
    qr_payload = models.CharField(max_length=160, unique=True)

    class Meta:
        db_table = "households_certificate"
        ordering = ["-issued_date", "-id"]

    def __str__(self) -> str:
        return f"{self.certificate_no} ({self.certificate_type})"
