from django.contrib import admin, messages
from django.contrib.auth import authenticate
from django.contrib.auth.decorators import permission_required
from django.db import connection, transaction
from django.shortcuts import redirect, render

from ..models import AnaliseEmenda, LogExecucao, RespostaAuditor


def _resetar_sequencias_sqlite(table_names):
    """Reseta o contador de autoincremento no SQLite para que o próximo ID comece em 1 (sequência zerada)."""
    if connection.vendor != "sqlite" or not table_names:
        return

    placeholders = ", ".join(["%s"] * len(table_names))
    with connection.cursor() as cursor:
        cursor.execute(
            f"DELETE FROM sqlite_sequence WHERE name IN ({placeholders})",
            table_names,
        )


@permission_required("core.delete_analiseemenda", raise_exception=True)
def limpar_dados_auditoria_view(request):
    """
    Página exclusiva do admin para apagar AnaliseEmenda, RespostaAuditor e LogExecucao,
    zerar a sequência de IDs no SQLite e exigir a senha do usuário atual.
    """
    modelos_alvo = [
        ("Análises de Emendas", AnaliseEmenda),
        ("Respostas de Questões de Controle", RespostaAuditor),
        ("Logs de Execução", LogExecucao),
    ]

    contagens = [
        {
            "nome": rotulo,
            "tabela": modelo._meta.db_table,
            "total": modelo.objects.count(),
        }
        for rotulo, modelo in modelos_alvo
    ]

    erro_senha = None

    if request.method == "POST":
        senha = request.POST.get("senha", "")
        confirmacao = request.POST.get("confirmar_limpeza")

        if confirmacao != "1":
            erro_senha = "Marque a caixa de confirmação antes de prosseguir."
        elif not senha:
            erro_senha = "Informe a sua senha para confirmar a limpeza."
        else:
            usuario_autenticado = authenticate(
                request,
                username=request.user.get_username(),
                password=senha,
            )
            if usuario_autenticado is None or usuario_autenticado != request.user:
                erro_senha = "Senha inválida. Nenhuma informação foi apagada."
            else:
                tabelas_db = [modelo._meta.db_table for _, modelo in modelos_alvo]

                with transaction.atomic():
                    # Ordem respeitando ForeignKeys (LogExecucao -> AnaliseEmenda com SET_NULL)
                    LogExecucao.objects.all().delete()
                    RespostaAuditor.objects.all().delete()
                    AnaliseEmenda.objects.all().delete()
                    _resetar_sequencias_sqlite(tabelas_db)

                messages.success(
                    request,
                    "Registros de Análises de Emendas, Respostas de Questões de Controle "
                    "e Logs de Execução removidos e sequência de IDs resetada.",
                )
                return redirect("admin:limpar_dados_auditoria")

    context = {
        **admin.site.each_context(request),
        "title": "Limpar Dados de Auditoria e Resetar Índices",
        "contagens": contagens,
        "erro_senha": erro_senha,
    }
    return render(request, "admin/limpar_dados_auditoria.html", context)