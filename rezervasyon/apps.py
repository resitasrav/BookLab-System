"""App konfigürasyonu: `rezervasyon` uygulaması için AppConfig.

Düşük bütçeli sunucularda SQLite eşzamanlılık ve I/O verimliliği için
bağlantı açılışında WAL modu, NORMAL senkronizasyon ve bellek içi önbellek
ayarlarını uygular.
"""

from django.apps import AppConfig
from django.db.backends.signals import connection_created


def _configure_sqlite(sender, connection, **kwargs):
    if connection.vendor != "sqlite":
        return
    db_name = str(connection.settings_dict.get("NAME", ""))
    is_memory = db_name == ":memory:" or "mode=memory" in db_name
    with connection.cursor() as cursor:
        if not is_memory:
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.execute("PRAGMA temp_store=MEMORY;")
        cursor.execute("PRAGMA cache_size=-8000;")  # ~8 MB sayfa önbelleği


class RezervasyonConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "rezervasyon"

    def ready(self):
        connection_created.connect(_configure_sqlite, dispatch_uid="booklab_sqlite_pragmas")
