from datetime import timedelta
from decimal import Decimal
import json
import shlex
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.ops.models import AuditLog, SystemSetting
from apps.ops.utils import colombo_now


def _json_safe(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return str(value)
    return json.loads(json.dumps(value, default=str))


def log_audit(
    *,
    user=None,
    action: str,
    entity_type: str = "",
    entity_id: str | int = "",
    old_value: Any = None,
    new_value: Any = None,
    ip_address: str | None = None,
) -> AuditLog:
    return AuditLog.objects.create(
        user=user if (user is not None and getattr(user, "is_authenticated", False)) else None,
        user_id_snapshot=str(user.pk) if (user is not None and getattr(user, "pk", None)) else "system",
        username_snapshot=getattr(user, "username", "system") if user is not None else "system",
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id != "" else "",
        old_value=_json_safe(old_value),
        new_value=_json_safe(new_value),
        ip_address=ip_address,
        timestamp=timezone.now(),
    )


def get_setting_value(key: str, default: str = "") -> str:
    row = SystemSetting.objects.alive().filter(key=key).first()
    return row.value if row is not None else default


@transaction.atomic
def update_setting(*, key: str, value: str, description: str | None = None, user=None) -> SystemSetting:
    setting, created = SystemSetting.objects.select_for_update().get_or_create(
        key=key,
        defaults={
            "value": value,
            "description": description or "",
            "updated_by": user if (user and user.is_authenticated) else None,
        },
    )
    old_val = None if created else {"value": setting.value, "description": setting.description}
    if not created:
        setting.value = value
        if description is not None:
            setting.description = description
        setting.is_deleted = False
        setting.updated_by = user if (user and user.is_authenticated) else None
        setting.save()
    log_audit(
        user=user,
        action="SETTING_UPDATED" if not created else "SETTING_CREATED",
        entity_type="SystemSetting",
        entity_id=setting.key,
        old_value=old_val,
        new_value={"value": setting.value, "description": setting.description},
    )
    return setting


def perform_online_sqlite_backup(
    backup_dir: Path | None = None,
    offsite_hook: str | None = None,
    source_db_path: Path | None = None,
) -> dict[str, Any]:
    """Perform a WAL-safe online SQLite backup using sqlite3 backup API."""
    target_dir = Path(backup_dir or settings.BACKUP_DIR)
    target_dir.mkdir(parents=True, exist_ok=True)
    source_path = Path(source_db_path or settings.DATABASES["default"]["NAME"])
    if not source_path.exists():
        raise FileNotFoundError(f"SQLite database not found at {source_path}")

    stamp = colombo_now().strftime("%Y%m%d_%H%M%S")
    dest_path = target_dir / f"mmws_backup_{stamp}.sqlite3"

    src_conn = sqlite3.connect(str(source_path), timeout=30)
    dst_conn = sqlite3.connect(str(dest_path))
    try:
        src_conn.backup(dst_conn)
        dst_conn.execute("PRAGMA integrity_check;")
    finally:
        dst_conn.close()
        src_conn.close()

    # Retention cleanup
    retention_days = int(settings.BACKUP_RETENTION_DAYS)
    cutoff = colombo_now() - timedelta(days=retention_days)
    pruned = []
    for f in target_dir.glob("mmws_backup_*.sqlite3"):
        if f != dest_path and f.stat().st_mtime < cutoff.timestamp():
            f.unlink(missing_ok=True)
            pruned.append(f.name)

    offsite_status = "skipped"
    hook = offsite_hook if offsite_hook is not None else settings.BACKUP_OFFSITE_HOOK
    if hook:
        cmd = shlex.split(hook) + [str(dest_path)]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300, check=False)
        offsite_status = "ok" if result.returncode == 0 else f"error:{result.returncode}:{result.stderr.strip()}"

    size_bytes = dest_path.stat().st_size
    log_audit(
        user=None,
        action="SQLITE_BACKUP_COMPLETED",
        entity_type="Backup",
        entity_id=dest_path.name,
        new_value={
            "path": str(dest_path),
            "size_bytes": size_bytes,
            "offsite_status": offsite_status,
            "pruned": pruned,
            "timezone": "Asia/Colombo",
        },
    )
    return {
        "file": str(dest_path),
        "filename": dest_path.name,
        "size_bytes": size_bytes,
        "timestamp_colombo": colombo_now().isoformat(),
        "offsite_status": offsite_status,
        "pruned_count": len(pruned),
    }


def get_client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")
