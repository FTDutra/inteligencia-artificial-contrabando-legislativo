from django.contrib import admin, messages
from django.db import connection, transaction
from django.shortcuts import redirect, render
from django.urls import path

from ..models import AnaliseEmenda, ConfiguracaoAplicacao, LogExecucao, RespostaAuditor
from .seedPrimario import carregar_seed_primario


@admin.register(ConfiguracaoAplicacao)
class ConfiguracaoAplicacaoAdmin(admin.ModelAdmin):
    change_list_template = "admin/core/configuracaoaplicacao/change_list.html"

    list_display = (
        "id",
        "numero_questoes",
        "modo_selecao",
        "ordem_apresentacao",
        "gemini_model_name",
        "ativo",
    )

    fieldsets = (
        (
            "Parâmetros de Exibição e Seleção",
            {
                "fields": ("numero_questoes", "modo_selecao", "ordem_apresentacao", "ativo")
            },
        ),
        (
            "Hugging Face",
            {
                "fields": ("huggingface_api_key",),
            },
        ),
        (
            "Pool de Chaves LLM (Rotação e Redundância)",
            {
                "fields": (
                    "llm_api_key_principal",
                    "llm_api_key_reserva_1",
                    "llm_api_key_reserva_2",
                    "gemini_model_name",
                ),
                "description": (
                    "Cadastre a chave principal e até duas chaves de contingência/rotação "
                    "para contornar limites de taxa (rate limit)."
                ),
            },
        ),
    )

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "carregar-seed-primario/",
                self.admin_site.admin_view(self.processar_seed_primario),
                name="core_configuracaoaplicacao_carregar_seed",
            ),
            path(
                "limpar-dados-auditoria/",
                self.admin_site.admin_view(self.processar_limpeza_auditoria),
                name="core_configuracaoaplicacao_limpar_auditoria",
            ),
        ]
        return custom_urls + urls

    def processar_seed_primario(self, request):
        if not self.has_change_permission(request):
            self.message_user(
                request,
                "Você não tem permissão para carregar o seed primário.",
                level=messages.ERROR,
            )
            return redirect("admin:core_configuracaoaplicacao_changelist")

        carregar_seed_primario(self, request, ConfiguracaoAplicacao.objects.none())
        return redirect("admin:core_configuracaoaplicacao_changelist")

    def _resetar_sequencias_id(self, tabelas):
        vendor = connection.vendor
        with connection.cursor() as cursor:
            if vendor == "sqlite":
                placeholders = ", ".join(["%s"] * len(tabelas))
                cursor.execute(
                    f"DELETE FROM sqlite_sequence WHERE name IN ({placeholders})",
                    tabelas,
                )
            elif vendor == "postgresql":
                tabelas_sql = ", ".join(f'"{t}"' for t in tabelas)
                cursor.execute(f"TRUNCATE TABLE {tabelas_sql} RESTART IDENTITY CASCADE;")

    def processar_limpeza_auditoria(self, request):
        if not request.user.is_superuser and not self.has_change_permission(request):
            self.message_user(
                request,
                "Você não tem permissão para limpar os dados de auditoria.",
                level=messages.ERROR,
            )
            return redirect("admin:core_configuracaoaplicacao_changelist")

        contagens = {
            "logs": LogExecucao.objects.count(),
            "respostas": RespostaAuditor.objects.count(),
            "analises": AnaliseEmenda.objects.count(),
        }

        if request.method == "POST":
            senha = request.POST.get("senha_confirmacao", "")
            if not senha or not request.user.check_password(senha):
                self.message_user(
                    request,
                    "Senha inválida. Nenhuma entrada foi removida.",
                    level=messages.ERROR,
                )
                return redirect("admin:core_configuracaoaplicacao_limpar_auditoria")

            tabelas = [
                LogExecucao._meta.db_table,
                RespostaAuditor._meta.db_table,
                AnaliseEmenda._meta.db_table,
            ]

            with transaction.atomic():
                LogExecucao.objects.all().delete()
                RespostaAuditor.objects.all().delete()
                AnaliseEmenda.objects.all().delete()
                self._resetar_sequencias_id(tabelas)

            self.message_user(
                request,
                (
                    f"Dados removidos e índices resetados "
                    f"(Logs: {contagens['logs']}, Respostas: {contagens['respostas']}, "
                    f"Análises: {contagens['analises']})."
                ),
                level=messages.SUCCESS,
            )
            return redirect("admin:core_configuracaoaplicacao_changelist")

        context = {
            **self.admin_site.each_context(request),
            "title": "Limpar Dados de Auditoria e Resetar Índices",
            "contagens": contagens,
            "opts": self.model._meta,
        }
        return render(
            request,
            "admin/core/configuracaoaplicacao/confirmar_limpeza_auditoria.html",
            context,
        )

    def has_add_permission(self, request):
        return not self.model.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False