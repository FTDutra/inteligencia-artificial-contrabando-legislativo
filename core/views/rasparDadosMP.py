import json

from django.http import JsonResponse
from django.views.decorators.http import require_POST

from ..services.extracaoLegal import raspar_dados_lei_mp


@require_POST
def raspar_dados_mp_ajax(request):
    """Recebe a URL da lei/MP e extrai número e ementa."""
    try:
        data = json.loads(request.body)
        url = (data.get("link_lei") or data.get("link_mp") or "").strip()
    except Exception:
        return JsonResponse({"sucesso": False, "mensagem": "Dados inválidos."}, status=400)

    if not url:
        return JsonResponse({"sucesso": False, "mensagem": "URL oficial inválida."}, status=400)

    try:
        dados = raspar_dados_lei_mp(url)
        return JsonResponse({"sucesso": True, **dados})
    except Exception as exc:
        return JsonResponse({"sucesso": False, "mensagem": str(exc)}, status=400)