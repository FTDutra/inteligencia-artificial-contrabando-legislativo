from django.shortcuts import render

from ..models import ApresentacaoPlataforma


def index_view(request):
    """Página inicial (Home) institucional."""
    apresentacao = ApresentacaoPlataforma.objects.first()
    return render(
        request,
        "core/index.html",
        {
            "apresentacao": apresentacao,
            "mostrar_logo": False,
        },
    )