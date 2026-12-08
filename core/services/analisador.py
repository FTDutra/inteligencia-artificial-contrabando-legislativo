import time
from typing import Any

from django.utils import timezone

from core.models import AnaliseEmenda, LogExecucao

from .classificadoresBERT import anotar_fracoes_com_eixos, diagnosticar_bert_jabuti
from .resultadoLLM import extrair_corpo_e_justificacao, gerar_parecer_gemini
from .segmentadorLegal import extrair_fracoes_artigo_paragrafo


def executar_pipeline_analise(analise_emenda_id: int):
    """
    Executa o pipeline síncrono completo em texto plano:
    1. Separa corpo e justificação, extrai frações (artigo > parágrafo) e classifica por eixo (BERT multi-rótulo).
    2. Executa diagnóstico geral (BERT jabuti + LLM) mantendo compatibilidade com o fluxo anterior.
    3. Persiste resultado consolidado com anotações por bloco para uso na view/HTML.
    """
    inicio_total = time.perf_counter()
    tempo_bert = 0.0
    tempo_gemini = 0.0
    instancia = None
    procedimento_nome = "pipeline_sincrono_eixos_jabuti_gemini"
    modelo_utilizado = "desconhecido"

    try:
        instancia = AnaliseEmenda.objects.get(pk=analise_emenda_id)
        instancia.status = "processando"
        instancia.save(update_fields=["status"])

        corpo_texto, justificacao_texto = extrair_corpo_e_justificacao(instancia)
        texto_plano_completo = "\n\n".join(
            parte for parte in [corpo_texto, justificacao_texto] if parte and parte.strip()
        )

        # Etapa 1: Segmentação, eixos por bloco e diagnóstico BERT jabuti
        inicio_bert = time.perf_counter()
        fracoes = extrair_fracoes_artigo_paragrafo(texto_plano_completo)
        blocos_anotados: list[dict[str, Any]] = anotar_fracoes_com_eixos(fracoes)
        diag_jabuti = diagnosticar_bert_jabuti(
            corpo_texto=corpo_texto,
            justificacao_texto=justificacao_texto,
            texto_plano_completo=texto_plano_completo,
        )
        tempo_bert = round(time.perf_counter() - inicio_bert, 4)

        # Etapa 2: Parecer qualitativo com LLM
        inicio_gemini = time.perf_counter()
        dados_llm, payload_classificador, modelo_utilizado = gerar_parecer_gemini(
            instancia=instancia,
            corpo_texto=corpo_texto,
            justificacao_texto=justificacao_texto,
            blocos_anotados=blocos_anotados,
            diagnostico_bert_detalhado=diag_jabuti["diagnostico_bert_detalhado"],
        )
        tempo_gemini = round(time.perf_counter() - inicio_gemini, 4)

        # Etapa 3: Consolidação e persistência
        resultado_consolidado = {
            "norma_jabuti": diag_jabuti["p_jabuti"],
            "norma_saudavel": diag_jabuti["p_saudavel"],
            "classificacao_final": diag_jabuti["classificacao_final"],
            "nivel_confianca": diag_jabuti["nivel_confianca"],
            "resposta_parecer": dados_llm.get("resposta_parecer"),
            "resposta_resumo": dados_llm.get("resposta_resumo"),
            "diagnostico_bert_detalhado": diag_jabuti["diagnostico_bert_detalhado"],
            "blocos_anotados": blocos_anotados,
            "payload_json": payload_classificador,
        }

        runtime_total = round(time.perf_counter() - inicio_total, 4)

        instancia.status = "concluido"
        instancia.resultado_json = resultado_consolidado
        if hasattr(instancia, "payload_json"):
            instancia.payload_json = payload_classificador
        instancia.runtime = runtime_total
        instancia.data_acesso = timezone.now()
        instancia.save()

        LogExecucao.objects.create(
            procedimento=procedimento_nome,
            analise_emenda=instancia,
            tempo_total_segundos=runtime_total,
            tempo_bert_segundos=tempo_bert,
            tempo_gemini_segundos=tempo_gemini,
            status="sucesso",
            modelo=modelo_utilizado,
            detalhes=f"Pipeline executado com sucesso ({len(blocos_anotados)} blocos anotados).",
        )

        return True, f"Análise executada com sucesso via {modelo_utilizado} (Runtime: {runtime_total}s)."

    except Exception as exc:
        runtime_total = round(time.perf_counter() - inicio_total, 4)
        erro_msg = str(exc)

        if instancia:
            instancia.status = "erro"
            instancia.resultado_json = {"erro": erro_msg}
            instancia.runtime = runtime_total
            instancia.save(update_fields=["status", "resultado_json", "runtime"])

        LogExecucao.objects.create(
            procedimento=procedimento_nome,
            analise_emenda=instancia,
            tempo_total_segundos=runtime_total,
            tempo_bert_segundos=tempo_bert,
            tempo_gemini_segundos=tempo_gemini,
            status="erro",
            modelo=modelo_utilizado,
            detalhes=erro_msg,
        )

        return False, erro_msg