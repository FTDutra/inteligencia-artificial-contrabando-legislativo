from django.http import JsonResponse
from django.views.decorators.http import require_POST

from ..services.extracaoLegal import extrair_corpo_e_justificacao_pdf


@require_POST
def processar_pdf_ajax(request):
    """Extrai corpo e justificação do PDF separadamente em formato JSON."""
    if "pdf_file" not in request.FILES:
        return JsonResponse({"sucesso": False, "mensagem": "Nenhum arquivo enviado."}, status=400)

    try:
        secoes = extrair_corpo_e_justificacao_pdf(request.FILES["pdf_file"])
        return JsonResponse(
            {
                "sucesso": True,
                "corpo": secoes["corpo"],
                "justificacao": secoes["justificacao"],
                "emenda_json": {
                    "corpo": secoes["corpo"],
                    "justificacao": secoes["justificacao"],
                },
            }
        )
    except Exception as exc:
        return JsonResponse({"sucesso": False, "mensagem": f"Erro ao ler o PDF: {str(exc)}"}, status=500)