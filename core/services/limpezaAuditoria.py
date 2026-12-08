from django.db import connection, transaction

from ..models import AnaliseEmenda, LogExecucao, RespostaAuditor


def limpar_dados_auditoria_e_resetar_indice():
    """
    Apaga todas as entradas de AnaliseEmenda, RespostaAuditor e LogExecucao
    e reseta a sequência de autoincremento para que o próximo registro inicie em 1.
    """
    modelos = [LogExecucao, RespostaAuditor, AnaliseEmenda]
    contagens = {m._meta.model_name: m.objects.count() for m in modelos}
    tabelas = [m._meta.db_table for m in modelos]
    vendor = connection.vendor

    with transaction.atomic():
        # Ordem respeitando FKs: LogExecucao -> RespostaAuditor -> AnaliseEmenda
        LogExecucao.objects.all().delete()
        RespostaAuditor.objects.all().delete()
        AnaliseEmenda.objects.all().delete()

        with connection.cursor() as cursor:
            if vendor == "sqlite":
                placeholders = ", ".join(["%s"] * len(tabelas))
                cursor.execute(
                    f"DELETE FROM sqlite_sequence WHERE name IN ({placeholders})",
                    tabelas,
                )
            elif vendor == "postgresql":
                tabelas_sql = ", ".join(f'"{t}"' for t in tabelas)
                cursor.execute(
                    f"TRUNCATE TABLE {tabelas_sql} RESTART IDENTITY CASCADE"
                )
            elif vendor == "mysql":
                for tabela in tabelas:
                    cursor.execute(f"ALTER TABLE `{tabela}` AUTO_INCREMENT = 1")

    return contagens