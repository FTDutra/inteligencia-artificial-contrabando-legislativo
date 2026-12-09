from django.contrib import admin
from django.db import models
from django.forms import Textarea
from django.utils.html import format_html

from ..models import MenuCabecalho


@admin.register(MenuCabecalho)
class MenuCabecalhoAdmin(admin.ModelAdmin):
    list_display = [
        "ordem",
        "titulo",
        "slug",
        "badge_status",
        "ativo",
    ]
    list_display_links = ["titulo"]
    list_filter = ["ativo"]
    search_fields = ["titulo", "slug", "conteudo"]
    list_editable = ["ordem", "ativo"]
    prepopulated_fields = {"slug": ("titulo",)}

    formfield_overrides = {
        models.TextField: {
            "widget": Textarea(attrs={"class": "markdown-editor", "rows": 8})
        },
    }

    class Media:
        css = {"all": ("https://cdn.jsdelivr.net/npm/easymde/dist/easymde.min.css",)}
        js = (
            "https://cdn.jsdelivr.net/npm/easymde/dist/easymde.min.js",
            "core/js/admin_markdown.js",
        )

    fieldsets = (
        (
            "Configuração do Menu",
            {
                "fields": (("titulo", "slug"), ("ordem", "ativo")),
                "description": "Defina o título exibido no topo, o identificador na URL e a ordem de exibição.",
            },
        ),
        (
            "Conteúdo da Página",
            {
                "fields": ("conteudo",),
                "description": "Conteúdo em Markdown exibido ao acessar a página deste item de menu.",
            },
        ),
    )

    @admin.display(description="Status")
    def badge_status(self, obj):
        if obj.ativo:
            return format_html(
                '<span style="background-color: #16a34a; color: white; padding: 2px 8px; border-radius: 4px; font-size: 11px;">{}</span>',
                "Ativo",
            )
        return format_html(
            '<span style="background-color: #64748b; color: white; padding: 2px 8px; border-radius: 4px; font-size: 11px;">{}</span>',
            "Inativo",
        )