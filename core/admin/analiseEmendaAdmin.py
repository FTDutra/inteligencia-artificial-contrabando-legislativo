import json

from django.contrib import admin
from django.http import HttpResponse

from ..models import AnaliseEmenda, RespostaAuditor


@admin.register(AnaliseEmenda)
class AnaliseEmendaAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'numero_mp',
        'chave_unica',
        'status',
        'data_acesso',
        'usuario',
    )
    list_filter = ('status', 'data_acesso')
    search_fields = ('numero_mp', 'chave_unica', 'ementa', 'emenda')
    readonly_fields = ('data_acesso', 'runtime')
    list_select_related = ('usuario',)
    actions = ['exportar_json', 'exportar_csv_tsv']

    @admin.action(description="Exportar Selecionados em JSON (Recomendado)")
    def exportar_json(self, request, queryset):
        dados = []
        for obj in queryset:
            # Busca todas as respostas de controle vinculadas a esta mesma chave única de sessão
            respostas_controle = list(
                RespostaAuditor.objects.filter(chave_unica=obj.chave_unica)
                .values('id', 'questao_id', 'resposta_marcada', 'tempo_resposta_segundos', 'respondido_em')
            )

            dados.append({
                'id': obj.id,
                'chave_unica': obj.chave_unica,
                'numero_mp': obj.numero_mp,
                'link_mp': obj.link_mp,  # Corrigido de link_ementa para link_mp
                'data_acesso': obj.data_acesso.isoformat() if obj.data_acesso else None,
                'ementa': obj.ementa,
                'emenda': obj.emenda,
                'status': obj.status,
                'status_display': obj.get_status_display(),
                'runtime': obj.runtime,
                'usuario': obj.usuario.username if obj.usuario else None,
                'resultado_ia': obj.resultado_json,
                'resposta_questionario_final': obj.resposta_questionario,
                'respostas_questoes_controle': respostas_controle
            })

        response = HttpResponse(
            json.dumps(dados, ensure_ascii=False, indent=2),
            content_type='application/json; charset=utf-8'
        )
        response['Content-Disposition'] = 'attachment; filename="export_analises_completas.json"'
        return response