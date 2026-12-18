from django.db import migrations

CREATE_TRIGGERS_SQL = [
    """
    CREATE TRIGGER IF NOT EXISTS prevent_fund_tx_update
    BEFORE UPDATE ON accounting_fund_transaction
    BEGIN
        SELECT RAISE(ABORT, 'FundTransaction rows are immutable and cannot be updated. Use a reversal entry.');
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS prevent_fund_tx_delete
    BEFORE DELETE ON accounting_fund_transaction
    BEGIN
        SELECT RAISE(ABORT, 'FundTransaction rows are immutable and cannot be deleted. Use a reversal entry.');
    END;
    """,
]

DROP_TRIGGERS_SQL = [
    "DROP TRIGGER IF EXISTS prevent_fund_tx_update;",
    "DROP TRIGGER IF EXISTS prevent_fund_tx_delete;",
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
        ("accounting", "0002_initial"),
    ]

    operations = [
        migrations.RunPython(install_triggers, remove_triggers),
    ]
