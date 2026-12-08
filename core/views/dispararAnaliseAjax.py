import json
from urllib.parse import urlparse

from django.http import JsonResponse
from django.utils import timezone
from django.utils.html import strip_tags

from ..models import AnaliseEmenda
from ..services.analisador import executar_pipeline_analise
from ..services.extracaoLegal import sanitizar_texto


def disparar_analise_ajax(request):
    """Executa o pipeline via AJAX montando JSON com corpo e justificação."""
    if request.method != "POST":
        return JsonResponse(
            {"sucesso": False, "mensagem": "Método não permitido para este endpoint."},
            status=405,
        )

    try:
        chave_sessao = request.session.get("chave_unica")
        if not request.session.get("termo_aceito") or not chave_sessao:
            return JsonResponse(
                {"sucesso": False, "mensagem": "Acesso negado. É necessário aceitar os termos da sessão."},
                status=403,
            )

        dados = json.loads(request.body)
        numero_mp = strip_tags(dados.get("numero_mp", "")).strip()
        link_mp = strip_tags(dados.get("link_lei") or dados.get("link_mp") or "").strip()
        ementa = strip_tags(dados.get("ementa", "")).strip()

        corpo = sanitizar_texto(dados.get("corpo", ""))
        justificacao = sanitizar_texto(dados.get("justificacao", ""))

        if not corpo and not justificacao and dados.get("emenda"):
            emenda_raw = dados.get("emenda")
            if isinstance(emenda_raw, dict):
                corpo = sanitizar_texto(emenda_raw.get("corpo", ""))
                justificacao = sanitizar_texto(emenda_raw.get("justificacao", ""))
            else:
                corpo = sanitizar_texto(str(emenda_raw))

        if not link_mp:
            return JsonResponse({"sucesso": False, "mensagem": "O link da proposição é obrigatório."})

        parsed_url = urlparse(link_mp)
        domain = parsed_url.netloc.lower()
        if not (domain.endswith(".leg.br") or domain.endswith(".gov.br")):
            return JsonResponse(
                {
                    "sucesso": False,
                    "mensagem": "A URL informada deve pertencer a um domínio oficial (.leg.br ou .gov.br).",
                },
            )

        payload_json = {
            "link_lei": link_mp,
            "numero_proposicao": numero_mp,
            "ementa": ementa,
            "emenda": {
                "corpo": corpo,
                "justificacao": justificacao,
            },
        }

        analise, created = AnaliseEmenda.objects.get_or_create(
            chave_unica=chave_sessao,
            defaults={
                "numero_mp": numero_mp,
                "link_mp": link_mp,
                "ementa": ementa,
                "emenda": json.dumps(payload_json["emenda"], ensure_ascii=False),
                "payload_json": payload_json,
                "data_acesso": timezone.now(),
                "status": "aguardando",
                "usuario": request.user if request.user.is_authenticated else None,
            },
        )

        if not created:
            analise.numero_mp = numero_mp
            analise.link_mp = link_mp
            analise.ementa = ementa
            analise.emenda = json.dumps(payload_json["emenda"], ensure_ascii=False)
            analise.payload_json = payload_json
            analise.status = "aguardando"
            analise.save()

        sucesso, mensagem = executar_pipeline_analise(analise.id)
        analise.refresh_from_db()

        if not sucesso:
            return JsonResponse(
                {"sucesso": False, "mensagem": f"Falha na execução do pipeline: {mensagem}"},
                status=500,
            )

        return JsonResponse(
            {
                "sucesso": True,
                "analise_id": analise.id,
                "status_final": analise.status,
                "runtime": analise.runtime,
                "chave_unica": analise.chave_unica,
                "resultado": analise.resultado_json,
            }
        )

    except Exception as exc:
        return JsonResponse({"sucesso": False, "mensagem": str(exc)}, status=500)