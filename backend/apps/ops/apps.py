from django.apps import AppConfig
from django.db.backends.signals import connection_created


def _configure_sqlite_pragmas(sender, connection, **kwargs):
    if connection.vendor != "sqlite":
        return
    with connection.cursor() as cursor:
        cursor.execute("PRAGMA journal_mode=WAL;")


class OpsConfig(AppConfig):
    name = "apps.ops"

    def ready(self):
        connection_created.connect(_configure_sqlite_pragmas, dispatch_uid="ops_sqlite_pragmas")