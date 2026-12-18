import os

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import User, UserRole
from apps.accounting.models import Fund, FundCode
from apps.ops.models import SystemSetting

INITIAL_FUNDS = [
    (FundCode.SANDHA, "Sandha Fund", "Monthly household subscription contributions."),
    (FundCode.ZAKAT, "Zakat Fund", "Obligatory Zakat collections restricted to eligible beneficiaries."),
    (FundCode.FITRAH, "Fitrah Fund", "Ramadan Zakat-ul-Fitrah collections."),
    (FundCode.SADAKAH, "Sadakah Fund", "Voluntary charity and welfare payouts."),
    (FundCode.JUMMA_TILL, "Jumma Till Fund", "Friday congregation cash box dual-signoff counts."),
]

INITIAL_SETTINGS = [
    ("SANDHA_STANDARD_FEE_LKR", str(settings.SANDHA_STANDARD_FEE_LKR), "Standard monthly Sandha fee in LKR"),
    (
        "SANDHA_ARREARS_THRESHOLD_MONTHS",
        str(settings.SANDHA_ARREARS_THRESHOLD_MONTHS),
        "Months in arrears before SMS reminder is sent",
    ),
    ("TIME_ZONE", "Asia/Colombo", "System operating timezone"),
]


class Command(BaseCommand):
    help = "Idempotently seed the 5 isolated funds, default settings, and initial SUPER_ADMIN user."

    @transaction.atomic
    def handle(self, *args, **options):
        for code, name, desc in INITIAL_FUNDS:
            fund, created = Fund.objects.get_or_create(
                code=code,
                defaults={"name": name, "description": desc, "is_active": True},
            )
            status_label = "created" if created else "exists"
            self.stdout.write(f"Fund {fund.code}: {status_label}")

        for key, value, desc in INITIAL_SETTINGS:
            setting, created = SystemSetting.objects.get_or_create(
                key=key,
                defaults={"value": value, "description": desc},
            )
            status_label = "created" if created else "exists"
            self.stdout.write(f"Setting {setting.key}: {status_label}")

        admin_username = os.environ.get("MMWS_ADMIN_USERNAME", "admin")
        admin_password = os.environ.get("MMWS_ADMIN_PASSWORD", "ChangeMe@123!")
        admin_email = os.environ.get("MMWS_ADMIN_EMAIL", "admin@masjid.lk")

        admin_user, created = User.objects.get_or_create(
            username=admin_username,
            defaults={
                "email": admin_email,
                "first_name": "System",
                "last_name": "Administrator",
                "role": UserRole.SUPER_ADMIN,
                "is_staff": True,
                "is_superuser": True,
                "is_active": True,
            },
        )
        if created:
            admin_user.set_password(admin_password)
            admin_user.save()
            self.stdout.write(self.style.SUCCESS(f"Created SUPER_ADMIN user: {admin_username}"))
        else:
            self.stdout.write(f"SUPER_ADMIN user already exists: {admin_username}")
