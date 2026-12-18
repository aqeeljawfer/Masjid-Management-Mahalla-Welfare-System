from django.contrib import admin

from apps.accounting.models import ExpenseVoucher, Fund, FundTransaction


@admin.register(Fund)
class FundAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "is_active")


@admin.register(FundTransaction)
class FundTransactionAdmin(admin.ModelAdmin):
    list_display = ("tx_no", "fund", "entry_type", "amount", "source_module", "transaction_date", "created_by")
    list_filter = ("fund", "entry_type", "source_module")
    search_fields = ("tx_no", "reference_no", "description")
    readonly_fields = [f.name for f in FundTransaction._meta.fields]

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ExpenseVoucher)
class ExpenseVoucherAdmin(admin.ModelAdmin):
    list_display = ("voucher_no", "fund", "payee", "category", "amount", "expense_date")
    list_filter = ("fund", "category")
