import json

from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.html import strip_tags

from ..models import AnaliseEmenda
from ..services.analisador import executar_pipeline_analise
from ..services.extracaoLegal import (
    extrair_corpo_e_justificacao_pdf,
    garantir_sessao_auditoria,
    montar_payload_classificador,
    raspar_dados_lei_mp,
)


def submissao_emenda_view(request):
    """
    Tela 1: recebe link da lei e PDF da emenda, separa corpo e justificação em JSON,
    executa o pipeline e redireciona para a tela de resultado + avaliação.
    """
    if not request.session.get("termo_aceito"):
        return redirect("core:analise_manual")

    chave_unica_sessao = garantir_sessao_auditoria(request)
    usuario = request.user if request.user.is_authenticated else None
    erro = None

    if request.method == "POST":
        link_lei = strip_tags(
            request.POST.get("link_lei") or request.POST.get("link_mp") or ""
        ).strip()
        pdf_file = request.FILES.get("pdf_file")

        if not link_lei:
            erro = "Informe o link oficial da lei ou proposição."
        elif not pdf_file:
            erro = "Envie o arquivo PDF da emenda a ser investigada."
        else:
            try:
                dados_lei = raspar_dados_lei_mp(link_lei)
                secoes_pdf = extrair_corpo_e_justificacao_pdf(pdf_file)
                payload_json = montar_payload_classificador(link_lei, dados_lei, secoes_pdf)

                texto_emenda_formatado = json.dumps(
                    {
                        "corpo": secoes_pdf["corpo"],
                        "justificacao": secoes_pdf["justificacao"],
                    },
                    ensure_ascii=False,
                )

                analise, created = AnaliseEmenda.objects.get_or_create(
                    chave_unica=chave_unica_sessao,
                    defaults={
                        "numero_mp": dados_lei["numero_mp"],
                        "link_mp": link_lei,
                        "ementa": dados_lei["ementa"],
                        "emenda": texto_emenda_formatado,
                        "payload_json": payload_json,
                        "data_acesso": timezone.now(),
                        "status": "aguardando",
                        "usuario": usuario,
                    },
                )

                if not created:
                    analise.numero_mp = dados_lei["numero_mp"]
                    analise.link_mp = link_lei
                    analise.ementa = dados_lei["ementa"]
                    analise.emenda = texto_emenda_formatado
                    analise.payload_json = payload_json
                    analise.status = "aguardando"
                    if usuario and not analise.usuario:
                        analise.usuario = usuario
                    analise.save()

                sucesso, mensagem = executar_pipeline_analise(analise.id)
                analise.refresh_from_db()

                if not sucesso:
                    erro = f"Falha na execução do pipeline: {mensagem}"
                else:
                    request.session["ultima_analise_id"] = analise.id
                    return redirect("core:resultado_analise", analise_id=analise.id)

            except Exception as exc:
                erro = str(exc)

    return render(
        request,
        "core/submissao_emenda.html",
        {
            "erro": erro,
            "chave_unica": chave_unica_sessao,
            "ultimas_analises": AnaliseEmenda.objects.all()[:10],
        },
    )