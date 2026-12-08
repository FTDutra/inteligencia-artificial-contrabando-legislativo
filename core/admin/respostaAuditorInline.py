from django.contrib import admin

from ..models import RespostaAuditor


# ==========================================
# INLINES
# ==========================================
class RespostaAuditorInline(admin.TabularInline):
    model = RespostaAuditor
    extra = 0
    readonly_fields = ('usuario', 'resposta_marcada', 'tempo_resposta_segundos', 'respondido_em')
    can_delete = False
    show_change_link = True
    classes = ('collapse',)
