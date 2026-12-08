from django.contrib import admin
from django.db import models
from django.forms import Textarea
from django.utils.html import format_html

from ..models import PerguntaPlataforma


@admin.register(PerguntaPlataforma)
class PerguntaPlataformaAdmin(admin.ModelAdmin):
    list_display = [
        'etapa_badge',
        'ordem',
        'enunciado_curto',
        'badge_tipo_resposta',
        'ativo'
    ]
    list_display_links = ['enunciado_curto']
    list_filter = ['etapa_numero', 'tipo_resposta', 'agrupamento', 'ativo']
    search_fields = ['enunciado', 'descricao', 'agrupamento', 'etapa_nome']
    list_editable = ['ativo', 'ordem']

    formfield_overrides = {
        models.TextField: {'widget': Textarea(attrs={'class': 'markdown-editor', 'rows': 3})},
    }

    class Media:
        css = {'all': ('https://cdn.jsdelivr.net/npm/easymde/dist/easymde.min.css',)}
        js = (
            'https://cdn.jsdelivr.net/npm/easymde/dist/easymde.min.js',
            'core/js/admin_markdown.js',
        )

    fieldsets = (
        ('Configuração da Etapa e Ordem', {
            'fields': (('etapa_numero', 'etapa_nome'), ('ordem', 'ativo')),
            'description': 'Configure a numeração sequencial da etapa e a ordem de exibição da pergunta.'
        }),
        ('Classificação', {
            'fields': ('agrupamento', 'tipo_resposta'),
        }),
        ('Conteúdo', {
            'fields': ('enunciado', 'descricao'),
        }),
    )

    @admin.display(description="Etapa", ordering="etapa_numero")
    def etapa_badge(self, obj):
        nome = f" - {obj.etapa_nome}" if obj.etapa_nome else ""
        return format_html(
            '<span style="background-color: #0284c7; color: white; padding: 3px 8px; border-radius: 4px; font-weight: 500; font-size: 11px;">Etapa {}{}</span>',
            obj.etapa_numero,
            nome
        )

    @admin.display(description="Enunciado")
    def enunciado_curto(self, obj):
        return (obj.enunciado[:60] + '...') if len(obj.enunciado) > 60 else obj.enunciado

    @admin.display(description="Tipo de Resposta")
    def badge_tipo_resposta(self, obj):
        labels = {
            'LIKERT_5': 'Likert (1-5)',
            'SIM_NAO': 'Sim / Não',
            'TEXTO': 'Texto Livre',
        }
        return format_html(
            '<span style="border: 1px solid #cbd5e1; padding: 2px 6px; border-radius: 4px; font-size: 11px;">{}</span>',
            labels.get(obj.tipo_resposta, obj.tipo_resposta)
        )