import csv

from django.contrib import admin
from django.http import HttpResponse

from ..models import (
    RespostaAuditor,
)


@admin.register(RespostaAuditor)
class RespostaAuditorAdmin(admin.ModelAdmin):
    list_display = ('id', 'usuario', 'mp_numero_display', 'classificacao_display', 'tamanho_display', 'respondido_em')
    list_filter = ('questao__tamanho_rotulo', 'questao__classificacao', 'respondido_em', 'usuario')
    search_fields = ('usuario__username', 'questao__mp_numero', 'resposta_marcada')
    actions = ['exportar_respostas_csv']
    list_select_related = ('usuario', 'questao')

    @admin.display(description="MP Número", ordering="questao__mp_numero")
    def mp_numero_display(self, obj):
        return obj.questao.mp_numero

    @admin.display(description="Classificação", ordering="questao__classificacao")
    def classificacao_display(self, obj):
        return obj.questao.classificacao

    @admin.display(description="Tamanho", ordering="questao__tamanho_rotulo")
    def tamanho_display(self, obj):
        return obj.questao.get_tamanho_rotulo_display()

    @admin.action(description="Exportar Respostas Selecionadas (CSV / Excel)")
    def exportar_respostas_csv(self, request, queryset):
        response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
        response['Content-Disposition'] = 'attachment; filename="export_respostas_controle.csv"'

        writer = csv.writer(response, delimiter=';')
        writer.writerow([
            'ID_Resposta', 'User_ID', 'Username', 'Email', 
            'Questao_ID', 'MP_Numero', 'Classificacao', 'Tamanho_Rotulo', 'Tamanho_Char',
            'Resposta_Marcada', 'Tempo_Segundos', 'Data_Resposta'
        ])

        for r in queryset.select_related('usuario', 'questao'):
            writer.writerow([
                r.id,
                r.usuario.id,
                r.usuario.username,
                r.usuario.email,
                r.questao.id,
                r.questao.mp_numero,
                r.questao.classificacao,
                r.questao.get_tamanho_rotulo_display(),
                r.questao.tamanho_char,
                r.resposta_marcada,
                r.tempo_resposta_segundos,
                r.respondido_em.strftime("%Y-%m-%d %H:%M:%S")
            ])

        return response