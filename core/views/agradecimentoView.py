from django.shortcuts import redirect, render


def agradecimento_view(request):
    """Página de encerramento protegida contra acesso direto via URL."""
    if not request.session.get("fluxo_concluido", False):
        return redirect("core:analise_manual")

    request.session.flush()
    return render(request, "core/agradecimento.html")