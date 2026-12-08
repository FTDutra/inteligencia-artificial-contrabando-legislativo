# import json

# from django.contrib import admin
# from django.http import HttpResponse

# from ..models import AnaliseEmenda, RespostaAuditor


# @admin.register(AnaliseEmenda)
# class AnaliseEmendaAdmin(admin.ModelAdmin):
#     list_display = (
#         'id',
#         'numero_mp',
#         'chave_unica',
#         'status',
#         'data_acesso',
#         'usuario',
#     )
#     list_filter = ('status', 'data_acesso')
#     search_fields = ('numero_mp', 'chave_unica', 'ementa', 'emenda')
#     readonly_fields = ('data_acesso', 'runtime')
#     list_select_related = ('usuario',)
#     actions = ['exportar_json', 'exportar_csv_tsv']

#     @admin.action(description="Exportar Selecionados em JSON (Recomendado)")
#     def exportar_json(self, request, queryset):
#         dados = []
#         for obj in queryset:
#             # Busca todas as respostas de controle vinculadas a esta mesma chave única de sessão
#             respostas_controle = list(
#                 RespostaAuditor.objects.filter(chave_unica=obj.chave_unica)
#                 .values('id', 'questao_id', 'resposta_marcada', 'tempo_resposta_segundos', 'respondido_em')
#             )

#             dados.append({
#                 'id': obj.id,
#                 'chave_unica': obj.chave_unica,
#                 'numero_mp': obj.numero_mp,
#                 'link_mp': obj.link_mp,  # Corrigido de link_ementa para link_mp
#                 'data_acesso': obj.data_acesso.isoformat() if obj.data_acesso else None,
#                 'ementa': obj.ementa,
#                 'emenda': obj.emenda,
#                 'status': obj.status,
#                 'status_display': obj.get_status_display(),
#                 'runtime': obj.runtime,
#                 'usuario': obj.usuario.username if obj.usuario else None,
#                 'resultado_ia': obj.resultado_json,
#                 'resposta_questionario_final': obj.resposta_questionario,
#                 'respostas_questoes_controle': respostas_controle
#             })

#         response = HttpResponse(
#             json.dumps(dados, ensure_ascii=False, indent=2),
#             content_type='application/json; charset=utf-8'
#         )
#         response['Content-Disposition'] = 'attachment; filename="export_analises_completas.json"'
#         return response

import csv
import datetime
import json
from io import StringIO

from django.contrib import admin
from django.http import HttpResponse
from django.urls import path

from ..models import AnaliseEmenda, RespostaAuditor


def _serializar_valor_json(valor):
    """Garante que campos JSONField ou strings JSON sejam tratados com segurança."""
    if valor is None:
        return None
    if isinstance(valor, (dict, list)):
        return valor
    if isinstance(valor, str):
        texto = valor.strip()
        if not texto:
            return None
        try:
            return json.loads(texto)
        except json.JSONDecodeError:
            return texto
    return valor


def _json_para_texto_csv(valor):
    """Converte estrutura JSON/objeto em string JSON compacta e estável para coluna CSV."""
    normalizado = _serializar_valor_json(valor)
    if normalizado is None:
        return ""
    if isinstance(normalizado, str):
        return normalizado
    return json.dumps(normalizado, ensure_ascii=False, default=str)


def _montar_registros_completos(queryset):
    """Monta a estrutura completa de análises + respostas de controle vinculadas por chave_unica."""
    chaves = list(queryset.values_list("chave_unica", flat=True).distinct())
    respostas_por_chave = {}

    if chaves:
        qs_respostas = (
            RespostaAuditor.objects.filter(chave_unica__in=chaves)
            .values(
                "id",
                "chave_unica",
                "questao_id",
                "resposta_marcada",
                "tempo_resposta_segundos",
                "respondido_em",
            )
            .order_by("id")
        )
        for resp in qs_respostas:
            item = dict(resp)
            if isinstance(item.get("respondido_em"), (datetime.datetime, datetime.date)):
                item["respondido_em"] = item["respondido_em"].isoformat()
            respostas_por_chave.setdefault(item.pop("chave_unica"), []).append(item)

    registros = []
    for obj in queryset.select_related("usuario").order_by("id"):
        resultado_ia = _serializar_valor_json(obj.resultado_json)
        questionario_final = _serializar_valor_json(obj.resposta_questionario)
        payload_entrada = _serializar_valor_json(obj.payload_json)
        respostas_controle = respostas_por_chave.get(obj.chave_unica, [])

        registros.append(
            {
                "id": obj.id,
                "chave_unica": obj.chave_unica,
                "numero_mp": obj.numero_mp,
                "link_mp": obj.link_mp,
                "data_acesso": obj.data_acesso.isoformat() if obj.data_acesso else None,
                "ementa": obj.ementa,
                "emenda": obj.emenda,
                "status": obj.status,
                "status_display": obj.get_status_display(),
                "runtime": obj.runtime,
                "usuario": obj.usuario.username if obj.usuario else None,
                "payload_json": payload_entrada,
                "resultado_ia": resultado_ia,
                "resposta_questionario_final": questionario_final,
                "respostas_questoes_controle": respostas_controle,
            }
        )
    return registros


def _gerar_resposta_json(registros, filename="export_todas_respostas.json"):
    payload = json.dumps(registros, ensure_ascii=False, indent=2, default=str)
    response = HttpResponse(payload, content_type="application/json; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def _gerar_resposta_csv(registros, filename="export_todas_respostas.csv"):
    buffer = StringIO()
    # utf-8-sig adiciona BOM para compatibilidade com planilhas em português
    buffer.write("\ufeff")

    writer = csv.writer(
        buffer,
        delimiter=";",
        quotechar='"',
        quoting=csv.QUOTE_ALL,
        lineterminator="\n",
    )

    cabecalho = [
        "id",
        "chave_unica",
        "numero_mp",
        "link_mp",
        "data_acesso",
        "ementa",
        "emenda",
        "status",
        "status_display",
        "runtime",
        "usuario",
        "payload_json",
        "resultado_ia",
        "resposta_questionario_final",
        "respostas_questoes_controle",
    ]
    writer.writerow(cabecalho)

    for reg in registros:
        writer.writerow(
            [
                reg["id"],
                reg["chave_unica"] or "",
                reg["numero_mp"] or "",
                reg["link_mp"] or "",
                reg["data_acesso"] or "",
                reg["ementa"] or "",
                reg["emenda"] or "",
                reg["status"] or "",
                reg["status_display"] or "",
                reg["runtime"] if reg["runtime"] is not None else "",
                reg["usuario"] or "",
                _json_para_texto_csv(reg["payload_json"]),
                _json_para_texto_csv(reg["resultado_ia"]),
                _json_para_texto_csv(reg["resposta_questionario_final"]),
                _json_para_texto_csv(reg["respostas_questoes_controle"]),
            ]
        )

    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@admin.register(AnaliseEmenda)
class AnaliseEmendaAdmin(admin.ModelAdmin):
    change_list_template = "admin/core/analiseemenda/change_list.html"
    list_display = (
        "id",
        "numero_mp",
        "chave_unica",
        "status",
        "data_acesso",
        "usuario",
    )
    list_filter = ("status", "data_acesso")
    search_fields = ("numero_mp", "chave_unica", "ementa", "emenda")
    readonly_fields = ("data_acesso", "runtime")
    list_select_related = ("usuario",)
    actions = ["exportar_selecionados_json", "exportar_selecionados_csv"]

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "exportar-todas-json/",
                self.admin_site.admin_view(self.exportar_todas_json_view),
                name="core_analiseemenda_exportar_todas_json",
            ),
            path(
                "exportar-todas-csv/",
                self.admin_site.admin_view(self.exportar_todas_csv_view),
                name="core_analiseemenda_exportar_todas_csv",
            ),
        ]
        return custom_urls + urls

    def exportar_todas_json_view(self, request):
        qs = self.get_queryset(request)
        registros = _montar_registros_completos(qs)
        return _gerar_resposta_json(registros, filename="export_todas_respostas.json")

    def exportar_todas_csv_view(self, request):
        qs = self.get_queryset(request)
        registros = _montar_registros_completos(qs)
        return _gerar_resposta_csv(registros, filename="export_todas_respostas.csv")

    @admin.action(description="Exportar Selecionados em JSON (Recomendado)")
    def exportar_selecionados_json(self, request, queryset):
        registros = _montar_registros_completos(queryset)
        return _gerar_resposta_json(registros, filename="export_analises_selecionadas.json")

    @admin.action(description="Exportar Selecionados em CSV")
    def exportar_selecionados_csv(self, request, queryset):
        registros = _montar_registros_completos(queryset)
        return _gerar_resposta_csv(registros, filename="export_analises_selecionadas.csv")