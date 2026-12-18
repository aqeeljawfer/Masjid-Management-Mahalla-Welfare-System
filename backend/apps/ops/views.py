from django.db import connection
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsClerkOrAbove, IsSuperAdmin
from apps.ops.models import AuditLog, SystemSetting
from apps.ops.serializers import AuditLogSerializer, SystemSettingSerializer
from apps.ops.services import perform_online_sqlite_backup, update_setting
from apps.ops.utils import colombo_now, get_mosque_metadata


class HealthCheckView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA journal_mode;")
            journal_mode = cursor.fetchone()[0]
            cursor.execute("PRAGMA synchronous;")
            synchronous = cursor.fetchone()[0]
            cursor.execute("PRAGMA foreign_keys;")
            foreign_keys = cursor.fetchone()[0]
        return Response(
            {
                "status": "ok",
                "timezone": "Asia/Colombo",
                "timestamp": colombo_now().isoformat(),
                "database": {
                    "vendor": connection.vendor,
                    "journal_mode": journal_mode,
                    "synchronous": synchronous,
                    "foreign_keys": foreign_keys,
                },
            }
        )


class MosqueMetadataView(APIView):
    permission_classes = [IsClerkOrAbove]

    def get(self, request):
        return Response(get_mosque_metadata())


class SystemSettingListUpdateView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        queryset = SystemSetting.objects.alive().order_by("key")
        return Response(SystemSettingSerializer(queryset, many=True).data)

    def post(self, request):
        key = str(request.data.get("key", "")).strip()
        value = str(request.data.get("value", ""))
        description = request.data.get("description")
        if not key:
            return Response({"detail": "Setting key is required."}, status=status.HTTP_400_BAD_REQUEST)
        setting = update_setting(key=key, value=value, description=description, user=request.user)
        return Response(SystemSettingSerializer(setting).data, status=status.HTTP_200_OK)


class AuditLogListView(generics.ListAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = AuditLogSerializer
    filterset_fields = ["action", "entity_type", "entity_id", "username_snapshot"]
    search_fields = ["action", "entity_type", "entity_id", "username_snapshot"]
    ordering_fields = ["timestamp", "id"]

    def get_queryset(self):
        return AuditLog.objects.all().order_by("-timestamp", "-id")


class TriggerBackupView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request):
        result = perform_online_sqlite_backup()
        return Response(result, status=status.HTTP_201_CREATED)
