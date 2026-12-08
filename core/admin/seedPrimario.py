import sqlite3
from pathlib import Path

from django.contrib import admin, messages
from django.db import connection, transaction


def _caminho_seed_parcial() -> Path:
    # core/admin/<modulo>.py -> parents[1] é core/
    core_dir = Path(__file__).resolve().parents[1]
    return core_dir / "static" / "db" / "seed_parcial.sql"


@admin.action(description="Carregar seed primário (seed_parcial.sql)")
def carregar_seed_primario(modeladmin, request, queryset):
    caminho_sql = _caminho_seed_parcial()

    if not caminho_sql.exists():
        modeladmin.message_user(
            request,
            f"Arquivo de seed não encontrado em: {caminho_sql}",
            level=messages.ERROR,
        )
        return

    sql_script = caminho_sql.read_text(encoding="utf-8")

    try:
        if connection.vendor == "sqlite":
            # Garante que a conexão do Django esteja aberta e usa executescript()
            connection.ensure_connection()
            with transaction.atomic():
                connection.connection.executescript(sql_script)
        else:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(sql_script)

        modeladmin.message_user(
            request,
            f"Seed primário carregado com sucesso a partir de {caminho_sql.name}.",
            level=messages.SUCCESS,
        )
    except (sqlite3.Error, Exception) as exc:
        modeladmin.message_user(
            request,
            f"Erro ao executar {caminho_sql.name}: {exc}",
            level=messages.ERROR,
        )