import json

from django.core.management.base import BaseCommand

from apps.sms_center.services import process_pending_outbox


class Command(BaseCommand):
    help = "Process pending SMS outbox messages with retry logic."

    def handle(self, *args, **options):
        result = process_pending_outbox()
        self.stdout.write(self.style.SUCCESS(json.dumps(result)))
