# from django.shortcuts import get_object_or_404, render

# from ..models import AnaliseEmenda, PerguntaPlataforma


# def detalhe_analise_view(request, analise_id):
#     """Exibe o relatório detalhado de uma análise específica do repositório."""
#     analise = get_object_or_404(AnaliseEmenda, id=analise_id)
#     perguntas_finais = PerguntaPlataforma.objects.filter(ativo=True).order_by("etapa_numero", "ordem")

#     context = {
#         "analise": analise,
#         "perguntas_finais": perguntas_finais,
#     }
#     return render(request, "core/detalhe_analise.html", context)

import json

from django.shortcuts import get_object_or_404, render

from ..models import AnaliseEmenda

EIXOS_CABECALHO = [
    ("aumento_custos_publicos", "Aumento de custos públicos"),
    ("reducao_receita", "Redução de receita"),
    ("cargos_estrutura", "Cargos e estrutura"),
    ("competencias", "Competências"),
    ("obrigacao_particulares", "Obrigação de particulares"),
    ("regras_orcamentarias_financeiras", "Regras orçamentárias e financeiras"),
    ("bem_direito_coletivo", "Bem ou direito coletivo"),
    ("favorecimento_grupo_especifico", "Favorecimento de grupo específico"),
    ("normas_trabalhistas_previdenciarias_coletivas", "Normas trabalhistas, previdenciárias e coletivas"),
]


def _normalizar_resultado_json(analise: AnaliseEmenda) -> dict:
    raw = analise.resultado_json
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    return {}


def _calcular_rotulo_risco(resultado: dict) -> str:
    prob = resultado.get("norma_jabuti")
    if prob is None:
        diag = resultado.get("diagnostico_bert_detalhado")
        if isinstance(diag, dict) and isinstance(diag.get("diagnostico_bert"), dict):
            probs = diag["diagnostico_bert"].get("probabilidades")
            if isinstance(probs, dict) and probs.get("jabuti") is not None:
                prob = probs["jabuti"]

    if prob is not None:
        try:
            p = float(prob)
            if p < 0.20:
                return "Muito Baixo risco de jabuti legislativo"
            if p < 0.40:
                return "Baixo risco de jabuti legislativo"
            if p < 0.60:
                return "Risco moderado de jabuti legislativo"
            if p < 0.80:
                return "Alto risco de jabuti legislativo"
            return "Muito Alto risco de jabuti legislativo"
        except (TypeError, ValueError):
            pass

    classif = str(resultado.get("classificacao_final") or "").strip().lower()
    if classif == "norma_jabuti":
        return "Alto risco de jabuti legislativo"
    if classif == "norma_saudavel":
        return "Baixo risco de jabuti legislativo"
    return "-"


def _extrair_faixa_confianca(resultado: dict) -> str:
    nivel = str(resultado.get("nivel_confianca") or "").strip()
    if nivel:
        return nivel
    diag = resultado.get("diagnostico_bert_detalhado")
    if isinstance(diag, dict) and isinstance(diag.get("diagnostico_bert"), dict):
        nivel_bert = str(diag["diagnostico_bert"].get("nivel_confianca") or "").strip()
        if nivel_bert:
            return nivel_bert
    return ""


def _montar_linhas_eixos(resultado: dict) -> list[dict]:
    blocos = resultado.get("blocos_anotados")
    if not isinstance(blocos, list):
        return []

    linhas = []
    for idx, bloco in enumerate(blocos, start=1):
        if not isinstance(bloco, dict):
            continue

        eixos_bloco = bloco.get("eixos") if isinstance(bloco.get("eixos"), dict) else {}
        ativos_lista = bloco.get("eixos_ativos") if isinstance(bloco.get("eixos_ativos"), list) else []

        colunas = []
        tem_sim = False
        for chave_eixo, _ in EIXOS_CABECALHO:
            info = eixos_bloco.get(chave_eixo) if isinstance(eixos_bloco.get(chave_eixo), dict) else {}
            pred = info.get("pred")
            ativo = bool(pred == 1 or chave_eixo in ativos_lista)
            if ativo:
                tem_sim = True
            prob_val = info.get("prob", "-")
            colunas.append(
                {
                    "chave": chave_eixo,
                    "ativo": ativo,
                    "label": "Sim" if ativo else "Não",
                    "prob": prob_val,
                }
            )

        id_fracao = bloco.get("id_fracao") or f"frac_{idx:03d}"
        linhas.append(
            {
                "anchor": f"bloco-{id_fracao}",
                "caminho": bloco.get("caminho") or id_fracao,
                "item_alvo": bloco.get("item_alvo") or "",
                "tem_sim": tem_sim,
                "colunas_eixos": colunas,
            }
        )

    return linhas


def detalhe_analise_view(request, analise_id):
    """Exibe o relatório detalhado de uma análise específica do repositório."""
    analise = get_object_or_404(AnaliseEmenda, id=analise_id)
    resultado_json = _normalizar_resultado_json(analise)
    rotulo_risco = _calcular_rotulo_risco(resultado_json)
    faixa_confianca = _extrair_faixa_confianca(resultado_json)
    linhas_eixos = _montar_linhas_eixos(resultado_json)

    context = {
        "analise": analise,
        "chave_unica": analise.chave_unica,
        "resultado_json": resultado_json,
        "rotulo_risco": rotulo_risco,
        "faixa_confianca": faixa_confianca,
        "eixos_cabecalho": EIXOS_CABECALHO,
        "linhas_eixos": linhas_eixos,
    }
    return render(request, "core/detalhe_analise.html", context)