from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.ops.models import BaseModel


class SmsProvider(models.TextChoices):
    NOTIFYLK = "NOTIFYLK", "Notify.lk"
    SMSGO = "SMSGO", "SMSGo.lk"


class SmsBatch(BaseModel):
    batch_no = models.CharField(max_length=40, unique=True, db_index=True)
    title = models.CharField(max_length=150)
    category = models.CharField(max_length=40, db_index=True)
    language = models.CharField(max_length=2, default="EN")
    provider = models.CharField(max_length=16, choices=SmsProvider.choices, default=SmsProvider.NOTIFYLK)
    total_count = models.PositiveIntegerField(default=0)
    sent_count = models.PositiveIntegerField(default=0)
    failed_count = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="sms_batches",
    )

    class Meta:
        db_table = "sms_batch"
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"{self.batch_no} - {self.title}"


class SmsOutbox(BaseModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SENT = "SENT", "Sent"
        FAILED = "FAILED", "Failed"

    batch = models.ForeignKey(
        SmsBatch,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="messages",
    )
    recipient_phone = models.CharField(max_length=24, db_index=True)
    recipient_name = models.CharField(max_length=150, blank=True, default="")
    message = models.TextField()
    language = models.CharField(max_length=2, default="EN")
    provider = models.CharField(max_length=16, choices=SmsProvider.choices, default=SmsProvider.NOTIFYLK)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    attempts = models.PositiveIntegerField(default=0)
    max_attempts = models.PositiveIntegerField(default=3)
    next_retry_at = models.DateTimeField(default=timezone.now, db_index=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    gateway_response = models.TextField(blank=True, default="")
    reference_type = models.CharField(max_length=50, blank=True, default="")
    reference_id = models.CharField(max_length=60, blank=True, default="")

    class Meta:
        db_table = "sms_outbox"
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"{self.recipient_phone} [{self.status}]"
