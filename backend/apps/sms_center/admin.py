from django.contrib import admin

from apps.sms_center.models import SmsBatch, SmsOutbox


@admin.register(SmsBatch)
class SmsBatchAdmin(admin.ModelAdmin):
    list_display = ("batch_no", "title", "category", "provider", "total_count", "sent_count", "failed_count")


@admin.register(SmsOutbox)
class SmsOutboxAdmin(admin.ModelAdmin):
    list_display = ("recipient_phone", "provider", "language", "status", "attempts", "created_at")
    list_filter = ("status", "provider", "language")
