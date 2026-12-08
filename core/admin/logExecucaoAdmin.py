from django.contrib import admin

from ..models import LogExecucao


@admin.register(LogExecucao)
class LogExecucaoAdmin(admin.ModelAdmin):
    list_display = ('id', 'procedimento', 'analise_emenda', 'tempo_total_segundos', 'tempo_bert_segundos', 'tempo_gemini_segundos', 'status', 'criado_em')
    list_filter = ('status', 'procedimento', 'criado_em')
    search_fields = ('procedimento', 'detalhes', 'analise_emenda__numero_ementa')
    readonly_fields = ('criado_em', 'tempo_total_segundos', 'tempo_bert_segundos', 'tempo_gemini_segundos')