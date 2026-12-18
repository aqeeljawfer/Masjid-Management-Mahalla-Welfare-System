from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.accounting.views import (
    ExpenseVoucherViewSet,
    FundTransactionViewSet,
    FundViewSet,
    MonthlyBalanceSheetView,
)

router = DefaultRouter()
router.register("funds", FundViewSet, basename="funds")
router.register("transactions", FundTransactionViewSet, basename="fund-transactions")
router.register("expenses", ExpenseVoucherViewSet, basename="expenses")

urlpatterns = [
    path("balance-sheet/", MonthlyBalanceSheetView.as_view(), name="balance-sheet"),
    path("", include(router.urls)),
]
