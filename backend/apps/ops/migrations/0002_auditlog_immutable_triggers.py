from django.db import migrations

CREATE_TRIGGERS_SQL = [
    """
    CREATE TRIGGER IF NOT EXISTS prevent_audit_log_update
    BEFORE UPDATE ON ops_audit_log
    BEGIN
        SELECT RAISE(ABORT, 'AuditLog rows are append-only and cannot be updated.');
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS prevent_audit_log_delete
    BEFORE DELETE ON ops_audit_log
    BEGIN
        SELECT RAISE(ABORT, 'AuditLog rows are append-only and cannot be deleted.');
    END;
    """,
]

DROP_TRIGGERS_SQL = [
    "DROP TRIGGER IF EXISTS prevent_audit_log_update;",
    "DROP TRIGGER IF EXISTS prevent_audit_log_delete;",
]


def install_triggers(apps, schema_editor):
    if schema_editor.connection.vendor == "sqlite":
        with schema_editor.connection.cursor() as cursor:
            for sql in CREATE_TRIGGERS_SQL:
                cursor.execute(sql)


def remove_triggers(apps, schema_editor):
    if schema_editor.connection.vendor == "sqlite":
        with schema_editor.connection.cursor() as cursor:
            for sql in DROP_TRIGGERS_SQL:
                cursor.execute(sql)


class Migration(migrations.Migration):
    dependencies = [
        ("ops", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(install_triggers, remove_triggers),
    ]
