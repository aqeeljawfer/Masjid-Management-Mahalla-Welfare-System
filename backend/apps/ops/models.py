from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class TimeStampedSoftDeleteQuerySet(models.QuerySet):
    def alive(self):
        return self.filter(is_deleted=False)

    def soft_delete(self):
        return self.update(is_deleted=True, updated_at=timezone.now())


class TimeStampedSoftDeleteManager(models.Manager):
    def get_queryset(self):
        return TimeStampedSoftDeleteQuerySet(self.model, using=self._db)

    def alive(self):
        return self.get_queryset().alive()


class BaseModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_deleted = models.BooleanField(default=False, db_index=True)

    objects = TimeStampedSoftDeleteManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True

    def soft_delete(self) -> None:
        self.is_deleted = True
        self.save(update_fields=["is_deleted", "updated_at"])


class SystemSetting(BaseModel):
    key = models.CharField(max_length=100, unique=True)
    value = models.TextField(blank=True, default="")
    description = models.CharField(max_length=255, blank=True, default="")
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="updated_settings",
    )

    class Meta:
        db_table = "ops_system_setting"
        ordering = ["key"]

    def __str__(self) -> str:
        return f"{self.key}={self.value}"


class AuditLog(models.Model):
    """Append-only immutable audit log enforced in Django and SQLite triggers."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="audit_logs",
    )
    user_id_snapshot = models.CharField(max_length=64, blank=True, default="")
    username_snapshot = models.CharField(max_length=150, blank=True, default="")
    action = models.CharField(max_length=120, db_index=True)
    entity_type = models.CharField(max_length=80, blank=True, default="", db_index=True)
    entity_id = models.CharField(max_length=80, blank=True, default="", db_index=True)
    old_value = models.JSONField(null=True, blank=True)
    new_value = models.JSONField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        db_table = "ops_audit_log"
        ordering = ["-timestamp", "-id"]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValidationError("AuditLog entries are append-only and cannot be modified.")
        if self.user_id and not self.user_id_snapshot:
            self.user_id_snapshot = str(self.user_id)
        if self.user and not self.username_snapshot:
            self.username_snapshot = self.user.username
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("AuditLog entries are append-only and cannot be deleted.")

    def __str__(self) -> str:
        return f"[{self.timestamp:%Y-%m-%d %H:%M}] {self.action} by {self.username_snapshot or 'system'}"
