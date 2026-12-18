from rest_framework import serializers

from apps.ops.models import AuditLog, SystemSetting


class SystemSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = SystemSetting
        fields = ["id", "key", "value", "description", "updated_at", "updated_by"]
        read_only_fields = ["id", "updated_at", "updated_by"]


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = [
            "id",
            "user",
            "user_id_snapshot",
            "username_snapshot",
            "action",
            "entity_type",
            "entity_id",
            "old_value",
            "new_value",
            "ip_address",
            "timestamp",
        ]
        read_only_fields = fields
