import json

from django.core.management.base import BaseCommand

from apps.ops.services import perform_online_sqlite_backup


class Command(BaseCommand):
    help = "Perform an online WAL-safe SQLite backup (Asia/Colombo) and run optional off-site sync hook."

    def handle(self, *args, **options):
        result = perform_online_sqlite_backup()
        self.stdout.write(self.style.SUCCESS(json.dumps(result, indent=2)))
