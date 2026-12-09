from django.shortcuts import render

from ..models import AnaliseEmenda, ApresentacaoPlataforma


def index_view(request):
    """Página inicial (Home) institucional."""
    apresentacao = ApresentacaoPlataforma.objects.first()
    total_emendas_processadas = AnaliseEmenda.objects.filter(
        status="concluido"
    ).count()

    return render(
        request,
        "core/index.html",
        {
            "apresentacao": apresentacao,
            "mostrar_logo": False,
            "total_emendas_processadas": total_emendas_processadas,
        },
    )