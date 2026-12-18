from django.urls import path

from apps.ops.reports_views import (
    DashboardSummaryView,
    ExportHouseholdsExcelView,
    ExportJanazaExcelView,
    ExportLedgerExcelView,
    ExportQurbaniExcelView,
    ExportSummaryPdfView,
)
from apps.ops.views import (
    AuditLogListView,
    HealthCheckView,
    MosqueMetadataView,
    SystemSettingListUpdateView,
    TriggerBackupView,
)

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="ops-health"),
    path("mosque/", MosqueMetadataView.as_view(), name="ops-mosque"),
    path("settings/", SystemSettingListUpdateView.as_view(), name="ops-settings"),
    path("audit-logs/", AuditLogListView.as_view(), name="ops-audit-logs"),
    path("backup/", TriggerBackupView.as_view(), name="ops-backup"),
    path("dashboard/", DashboardSummaryView.as_view(), name="ops-dashboard"),
    path("reports/households.xlsx", ExportHouseholdsExcelView.as_view(), name="report-households-xlsx"),
    path("reports/funds.xlsx", ExportLedgerExcelView.as_view(), name="report-funds-xlsx"),
    path("reports/qurbani.xlsx", ExportQurbaniExcelView.as_view(), name="report-qurbani-xlsx"),
    path("reports/janaza.xlsx", ExportJanazaExcelView.as_view(), name="report-janaza-xlsx"),
    path("reports/summary.pdf", ExportSummaryPdfView.as_view(), name="report-summary-pdf"),
]
