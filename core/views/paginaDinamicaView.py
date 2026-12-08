import markdown
from django.shortcuts import get_object_or_404, render

from ..models import MenuCabecalho


def pagina_dinamica_view(request, slug):
    """Renderiza as páginas dinâmicas do cabeçalho com base no slug."""
    menu = get_object_or_404(MenuCabecalho, slug=slug, ativo=True)
    menu.conteudo_html = markdown.markdown(
        menu.conteudo,
        extensions=["extra", "nl2br", "sane_lists"],
    )
    return render(request, "core/pagina_dinamica.html", {"menu": menu})