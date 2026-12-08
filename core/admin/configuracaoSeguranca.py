from django.contrib import admin
from django.db import models
from django.forms import Textarea

from ..models import ConfiguracaoSeguranca, MenuCabecalho


# ==========================================
# 1. CONFIGURAÇÃO DE SEGURANÇA (SINGLETON)
# ==========================================
@admin.register(ConfiguracaoSeguranca)
class ConfiguracaoSegurancaAdmin(admin.ModelAdmin):
    list_display = ['__str__', 'max_tentativas', 'tempo_bloqueio_minutos']

    def has_add_permission(self, request):
        return not self.model.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MenuCabecalho)
class MenuCabecalhoAdmin(admin.ModelAdmin):
    list_display = ['titulo', 'ordem', 'slug', 'ativo']
    list_display_links = ['titulo']
    list_editable = ['ordem', 'ativo']
    search_fields = ['titulo', 'slug', 'conteudo']
    prepopulated_fields = {'slug': ('titulo',)}

    formfield_overrides = {
        models.TextField: {'widget': Textarea(attrs={'class': 'markdown-editor'})},
    }

    class Media:
        css = {
            'all': ('https://cdn.jsdelivr.net/npm/easymde/dist/easymde.min.css',)
        }
        js = (
            'https://cdn.jsdelivr.net/npm/easymde/dist/easymde.min.js',
            'core/js/admin_markdown.js',
        )