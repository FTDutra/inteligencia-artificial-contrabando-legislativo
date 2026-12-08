from django.shortcuts import render


def handler_404(request, exception):
    """Handler global para página não encontrada (404)."""
    return render(request, "core/erro.html", {"codigo_erro": 404}, status=404)


def handler_405(request, exception=None, *args, **kwargs):
    """Handler global para método não permitido (405)."""
    return render(request, "core/erro.html", {"codigo_erro": 405}, status=405)


def handler_500(request):
    """Handler global para erro interno do servidor (500)."""
    return render(request, "core/erro.html", {"codigo_erro": 500}, status=500)