from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render

from ..models import AnaliseEmenda


def historico_analises_view(request):
    """Exibe o repositório completo de análises com filtros de busca, status e paginação."""
    query = request.GET.get("q", "").strip() if request.method == "GET" else ""
    status_filtro = request.GET.get("status", "").strip() if request.method == "GET" else ""

    analises_qs = AnaliseEmenda.objects.select_related("usuario").all().order_by("-data_acesso")

    if query:
        analises_qs = analises_qs.filter(
            Q(numero_mp__icontains=query)
            | Q(ementa__icontains=query)
            | Q(chave_unica__icontains=query)
        )

    if status_filtro:
        analises_qs = analises_qs.filter(status=status_filtro)

    paginator = Paginator(analises_qs, 10)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {
        "page_obj": page_obj,
        "query": query,
        "status_filtro": status_filtro,
        "status_choices": AnaliseEmenda.STATUS_CHOICES,
    }
    return render(request, "core/historico_analises.html", context)