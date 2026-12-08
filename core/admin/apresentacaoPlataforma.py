from django.contrib import admin
from django.db import models
from django.forms import Textarea

from ..models import ApresentacaoPlataforma


# ==========================================
# 3. INSTITUCIONAL E QUESTIONÁRIOS
# ==========================================
@admin.register(ApresentacaoPlataforma)
class ApresentacaoPlataformaAdmin(admin.ModelAdmin):
    list_display = ['__str__', 'atualizado_em']

    formfield_overrides = {
        models.TextField: {'widget': Textarea(attrs={'class': 'markdown-editor'})},
    }

    class Media:
        css = {'all': ('https://cdn.jsdelivr.net/npm/easymde/dist/easymde.min.css',)}
        js = (
            'https://cdn.jsdelivr.net/npm/easymde/dist/easymde.min.js',
            'core/js/admin_markdown.js',
        )

    def has_add_permission(self, request):
        return not self.model.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False