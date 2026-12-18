from django.contrib import admin

from apps.sandha.models import SandhaAssessment, SandhaPayment


@admin.register(SandhaAssessment)
class SandhaAssessmentAdmin(admin.ModelAdmin):
    list_display = ("household", "year", "month", "amount_due", "amount_paid", "status")
    list_filter = ("year", "month", "status")


@admin.register(SandhaPayment)
class SandhaPaymentAdmin(admin.ModelAdmin):
    list_display = ("receipt_no", "household", "payment_type", "total_amount", "payment_date")
    list_filter = ("payment_type", "payment_method", "payment_date")
