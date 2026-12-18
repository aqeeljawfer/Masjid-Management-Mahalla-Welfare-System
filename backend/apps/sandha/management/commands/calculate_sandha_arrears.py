import json

from django.core.management.base import BaseCommand

from apps.sandha.services import run_monthly_arrears_job


class Command(BaseCommand):
    help = "Run the 1st-of-month Sandha arrears calculation job (Asia/Colombo)."

    def handle(self, *args, **options):
        result = run_monthly_arrears_job()
        self.stdout.write(self.style.SUCCESS(json.dumps(result)))
