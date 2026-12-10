import csv

from django.contrib import admin
from django.http import HttpResponse

from ..models import RespostaAuditor

ROTULOS_POSITIVOS = {"true", "1", "sim", "jabuti", "norma_jabuti", "jabuti legislativo", "positivo"}
ROTULOS_NEGATIVOS = {
    "false",
    "0",
    "nao",
    "não",
    "saudavel",
    "saudável",
    "norma_saudavel",
    "norma_saudável",
    "nao_jabuti",
    "não_jabuti",
    "negativo",
    "falso",
}


def _normalizar_binario(valor):
    if valor is None:
        return None
    if isinstance(valor, bool):
        return valor
    texto = str(valor).strip().lower()
    if texto in ROTULOS_POSITIVOS:
        return True
    if texto in ROTULOS_NEGATIVOS:
        return False
    return None


def _avaliou_correto(resposta_marcada, classificacao_gt):
    pred = _normalizar_binario(resposta_marcada)
    gt = _normalizar_binario(classificacao_gt)
    if pred is None or gt is None:
        return None
    return pred == gt


@admin.register(RespostaAuditor)
class RespostaAuditorAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "usuario",
        "mp_numero_display",
        "ground_truth_display",
        "acertou_display",
        "tamanho_display",
        "respondido_em",
    )
    list_filter = ("questao__tamanho_rotulo", "questao__classificacao", "respondido_em", "usuario")
    search_fields = ("usuario__username", "questao__mp_numero", "resposta_marcada")
    actions = ["exportar_respostas_csv"]
    list_select_related = ("usuario", "questao")

    @admin.display(description="MP Número", ordering="questao__mp_numero")
    def mp_numero_display(self, obj):
        return obj.questao.mp_numero

    @admin.display(description="Ground Truth", ordering="questao__classificacao")
    def ground_truth_display(self, obj):
        return obj.questao.classificacao

    @admin.display(description="Acertou?", boolean=True)
    def acertou_display(self, obj):
        return _avaliou_correto(obj.resposta_marcada, obj.questao.classificacao)

    @admin.display(description="Tamanho", ordering="questao__tamanho_rotulo")
    def tamanho_display(self, obj):
        return obj.questao.get_tamanho_rotulo_display()

    @admin.action(description="Exportar Respostas Selecionadas (CSV / Excel)")
    def exportar_respostas_csv(self, request, queryset):
        response = HttpResponse(content_type="text/csv; charset=utf-8-sig")
        response["Content-Disposition"] = 'attachment; filename="export_respostas_controle.csv"'

        writer = csv.writer(response, delimiter=";")
        writer.writerow([
            "ID_Resposta",
            "User_ID",
            "Username",
            "Email",
            "Questao_ID",
            "MP_Numero",
            "Ground_Truth",
            "Acertou",
            "Tamanho_Rotulo",
            "Tamanho_Char",
            "Resposta_Marcada",
            "Tempo_Segundos",
            "Data_Resposta",
        ])

        for r in queryset.select_related("usuario", "questao"):
            acertou = _avaliou_correto(r.resposta_marcada, r.questao.classificacao)
            writer.writerow([
                r.id,
                r.usuario.id if r.usuario else "",
                r.usuario.username if r.usuario else "",
                r.usuario.email if r.usuario else "",
                r.questao.id,
                r.questao.mp_numero,
                r.questao.classificacao,
                "" if acertou is None else ("Sim" if acertou else "Não"),
                r.questao.get_tamanho_rotulo_display(),
                r.questao.tamanho_char,
                r.resposta_marcada,
                r.tempo_resposta_segundos,
                r.respondido_em.strftime("%Y-%m-%d %H:%M:%S") if r.respondido_em else "",
            ])

        return response