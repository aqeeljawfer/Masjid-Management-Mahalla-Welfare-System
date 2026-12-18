from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/ops/", include("apps.ops.urls")),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/households/", include("apps.households.urls")),
    path("api/accounting/", include("apps.accounting.urls")),
    path("api/sandha/", include("apps.sandha.urls")),
    path("api/janaza/", include("apps.janaza.urls")),
    path("api/qurbani/", include("apps.qurbani.urls")),
    path("api/jumma-till/", include("apps.jumma_till.urls")),
    path("api/sms/", include("apps.sms_center.urls")),
]
