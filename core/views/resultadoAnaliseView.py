# import json

# from django.shortcuts import get_object_or_404, redirect, render

# from ..models import AnaliseEmenda, PerguntaPlataforma

# EIXOS_NORMATIVOS_CONFIG = [
#     ("aumento_custos_publicos", "Aumento de custos públicos"),
#     ("reducao_receita", "Redução de receita"),
#     ("cargos_estrutura", "Cargos e estrutura"),
#     ("competencias", "Competências"),
#     ("obrigacao_particulares", "Obrigação a particulares"),
#     ("regras_orcamentarias_financeiras", "Regras orçamentárias e financeiras"),
#     ("bem_direito_coletivo", "Bem ou direito coletivo"),
#     ("favorecimento_grupo_especifico", "Favorecimento a grupo específico"),
#     ("normas_trabalhistas_previdenciarias_coletivas", "Normas trabalhistas, previdenciárias e coletivas"),
# ]


# def _construir_linhas_eixos(resultado_json):
#     """Pré-processa blocos_anotados para apresentação direta na tabela do template."""
#     if not isinstance(resultado_json, dict):
#         return []

#     blocos = resultado_json.get("blocos_anotados") or []
#     linhas = []

#     for idx, bloco in enumerate(blocos, start=1):
#         if not isinstance(bloco, dict):
#             continue

#         eixos_raw = bloco.get("eixos") if isinstance(bloco.get("eixos"), dict) else {}
#         ativos_lista = set(bloco.get("eixos_ativos") or [])

#         colunas_eixos = []
#         tem_sim = False

#         for chave_eixo, rotulo_eixo in EIXOS_NORMATIVOS_CONFIG:
#             info = eixos_raw.get(chave_eixo) or {}
#             pred = info.get("pred", 0)
#             prob = info.get("prob", 0.0)
#             ativo = bool(pred == 1 or chave_eixo in ativos_lista)
#             if ativo:
#                 tem_sim = True

#             colunas_eixos.append(
#                 {
#                     "chave": chave_eixo,
#                     "rotulo": rotulo_eixo,
#                     "ativo": ativo,
#                     "label": "Sim" if ativo else "Não",
#                     "prob": prob,
#                 }
#             )

#         linhas.append(
#             {
#                 "anchor": f"disp-{idx}",
#                 "caminho": bloco.get("caminho") or f"bloco_{idx}",
#                 "item_alvo": bloco.get("item_alvo") or "",
#                 "colunas_eixos": colunas_eixos,
#                 "tem_sim": tem_sim,
#             }
#         )

#     return linhas


# def _classificar_faixa_confianca(prob_maxima):
#     if prob_maxima > 0.90:
#         return "Muito alta"
#     if prob_maxima >= 0.70:
#         return "Alta"
#     if prob_maxima >= 0.60:
#         return "Moderada-alta"
#     if prob_maxima >= 0.55:
#         return "Média"
#     return "Baixa"


# def _rotulo_risco_jabuti(p_jabuti, classificacao_final):
#     if classificacao_final == "norma_jabuti":
#         if p_jabuti > 0.90:
#             return "Risco muito alto de jabuti"
#         if p_jabuti >= 0.70:
#             return "Alto risco de jabuti"
#         if p_jabuti >= 0.60:
#             return "Risco moderado-alto de jabuti"
#         if p_jabuti >= 0.55:
#             return "Risco médio de jabuti"
#         return "Risco limítrofe de jabuti"
#     return "Baixo indício de jabuti"


# def _extrair_respostas_questionario(post_data):
#     respostas_dict = {}
#     for key, value in post_data.items():
#         if key.startswith("pergunta_") and value.strip():
#             pergunta_id = key.split("_", 1)[1]
#             respostas_dict[f"pergunta_{pergunta_id}"] = value.strip()

#     raw_trechos = (post_data.get("concordancia_trechos") or "").strip()
#     if raw_trechos:
#         try:
#             votos_trechos = json.loads(raw_trechos)
#             if isinstance(votos_trechos, dict):
#                 trechos_validados = {}
#                 for anchor, dados_voto in votos_trechos.items():
#                     if not isinstance(dados_voto, dict):
#                         continue
#                     voto = dados_voto.get("voto")
#                     if voto in ("positivo", "falso"):
#                         trechos_validados[str(anchor)] = {
#                             "caminho": str(dados_voto.get("caminho") or ""),
#                             "voto": voto,
#                         }
#                 respostas_dict["concordancia_trechos"] = trechos_validados
#         except json.JSONDecodeError:
#             pass

#     return respostas_dict


# def resultado_analise_view(request, analise_id):
#     """
#     Tela 2: exibe a avaliação do modelo (JSON/resultado) e, na mesma página ao final,
#     permite que o usuário envie a avaliação final (questionário) e a concordância por trecho.
#     """
#     analise = get_object_or_404(AnaliseEmenda, id=analise_id)
#     perguntas_finais = PerguntaPlataforma.objects.filter(ativo=True).order_by("etapa_numero", "ordem")
#     usuario = request.user if request.user.is_authenticated else None

#     if request.method == "POST" and "enviar_questionario_final" in request.POST:
#         analise.resposta_questionario = _extrair_respostas_questionario(request.POST)
#         if usuario and not analise.usuario:
#             analise.usuario = usuario
#         analise.save(update_fields=["resposta_questionario", "usuario"])

#         request.session["fluxo_concluido"] = True
#         for k in [
#             "questoes_sessao_ids",
#             "respondidas_ids",
#             "termo_aceito",
#             "uuid_auditor",
#             "chave_unica",
#             "ultima_analise_id",
#         ]:
#             request.session.pop(k, None)

#         return redirect("core:agradecimento")

#     resultado_dict = analise.resultado_json if isinstance(analise.resultado_json, dict) else {}
#     p_jabuti = float(resultado_dict.get("norma_jabuti") or 0.0)
#     p_saudavel = float(resultado_dict.get("norma_saudavel") or 0.0)
#     classificacao_final = resultado_dict.get("classificacao_final") or ""
#     prob_maxima = max(p_jabuti, p_saudavel)

#     return render(
#         request,
#         "core/resultado_analise.html",
#         {
#             "analise": analise,
#             "resultado_json": resultado_dict,
#             "rotulo_risco": _rotulo_risco_jabuti(p_jabuti, classificacao_final),
#             "faixa_confianca": _classificar_faixa_confianca(prob_maxima),
#             "eixos_cabecalho": EIXOS_NORMATIVOS_CONFIG,
#             "linhas_eixos": _construir_linhas_eixos(resultado_dict),
#             "perguntas_finais": perguntas_finais,
#             "chave_unica": request.session.get("chave_unica") or analise.chave_unica,
#         },
#     )

import json

from django.shortcuts import get_object_or_404, redirect, render

from ..models import AnaliseEmenda, PerguntaPlataforma

EIXOS_NORMATIVOS_CONFIG = [
    ("aumento_custos_publicos", "Aumento de custos públicos"),
    ("reducao_receita", "Redução de receita"),
    ("cargos_estrutura", "Cargos e estrutura"),
    ("competencias", "Competências"),
    ("obrigacao_particulares", "Obrigação a particulares"),
    ("regras_orcamentarias_financeiras", "Regras orçamentárias e financeiras"),
    ("bem_direito_coletivo", "Bem ou direito coletivo"),
    ("favorecimento_grupo_especifico", "Favorecimento a grupo específico"),
    ("normas_trabalhistas_previdenciarias_coletivas", "Normas trabalhistas, previdenciárias e coletivas"),
]


def _construir_linhas_eixos(resultado_json):
    """Pré-processa blocos_anotados para apresentação direta na tabela do template."""
    if not isinstance(resultado_json, dict):
        return []

    blocos = resultado_json.get("blocos_anotados") or []
    linhas = []

    for idx, bloco in enumerate(blocos, start=1):
        if not isinstance(bloco, dict):
            continue

        eixos_raw = bloco.get("eixos") if isinstance(bloco.get("eixos"), dict) else {}
        ativos_lista = set(bloco.get("eixos_ativos") or [])

        colunas_eixos = []
        tem_sim = False

        for chave_eixo, rotulo_eixo in EIXOS_NORMATIVOS_CONFIG:
            info = eixos_raw.get(chave_eixo) or {}
            pred = info.get("pred", 0)
            prob = info.get("prob", 0.0)
            ativo = bool(pred == 1 or chave_eixo in ativos_lista)
            if ativo:
                tem_sim = True

            colunas_eixos.append(
                {
                    "chave": chave_eixo,
                    "rotulo": rotulo_eixo,
                    "ativo": ativo,
                    "label": "Sim" if ativo else "Não",
                    "prob": prob,
                }
            )

        linhas.append(
            {
                "anchor": f"disp-{idx}",
                "caminho": bloco.get("caminho") or f"bloco_{idx}",
                "item_alvo": bloco.get("item_alvo") or "",
                "colunas_eixos": colunas_eixos,
                "tem_sim": tem_sim,
            }
        )

    return linhas


def _preparar_perguntas_finais(queryset_perguntas):
    """Anexa opcoes_escala a cada pergunta sem mutar instâncias não salvas."""
    perguntas_preparadas = []
    for p in queryset_perguntas:
        usa_escala = (
            p.tipo_resposta == "LIKERT_5"
            or bool(p.usa_escala_likert)
            or bool((p.escala_definicao or "").strip())
        )
        opcoes_escala = []
        if usa_escala and p.tipo_resposta != "SIM_NAO":
            mapa = p.obter_mapa_escala()
            opcoes_escala = [
                {"valor": val, "rotulo": mapa.get(val, val)}
                for val in ("1", "2", "3", "4", "5")
            ]

        p.usa_escala_render = usa_escala
        p.opcoes_escala = opcoes_escala
        perguntas_preparadas.append(p)
    return perguntas_preparadas


def _classificar_faixa_confianca(prob_maxima):
    if prob_maxima > 0.90:
        return "Muito alta"
    if prob_maxima >= 0.70:
        return "Alta"
    if prob_maxima >= 0.60:
        return "Moderada-alta"
    if prob_maxima >= 0.55:
        return "Média"
    return "Baixa"


def _rotulo_risco_jabuti(p_jabuti, classificacao_final):
    if classificacao_final == "norma_jabuti":
        if p_jabuti > 0.90:
            return "Risco muito alto de jabuti"
        if p_jabuti >= 0.70:
            return "Alto risco de jabuti"
        if p_jabuti >= 0.60:
            return "Risco moderado-alto de jabuti"
        if p_jabuti >= 0.55:
            return "Risco médio de jabuti"
        return "Risco limítrofe de jabuti"
    return "Baixo indício de jabuti"


def _extrair_respostas_questionario(post_data):
    respostas_dict = {}
    for key, value in post_data.items():
        if key.startswith("pergunta_") and value.strip():
            pergunta_id = key.split("_", 1)[1]
            respostas_dict[f"pergunta_{pergunta_id}"] = value.strip()

    raw_trechos = (post_data.get("concordancia_trechos") or "").strip()
    if raw_trechos:
        try:
            votos_trechos = json.loads(raw_trechos)
            if isinstance(votos_trechos, dict):
                trechos_validados = {}
                for anchor, dados_voto in votos_trechos.items():
                    if not isinstance(dados_voto, dict):
                        continue
                    voto = dados_voto.get("voto")
                    if voto in ("positivo", "falso"):
                        trechos_validados[str(anchor)] = {
                            "caminho": str(dados_voto.get("caminho") or ""),
                            "voto": voto,
                        }
                respostas_dict["concordancia_trechos"] = trechos_validados
        except json.JSONDecodeError:
            pass

    return respostas_dict


def resultado_analise_view(request, analise_id):
    """
    Tela 2: exibe a avaliação do modelo (JSON/resultado) e, na mesma página ao final,
    permite que o usuário envie a avaliação final (questionário) e a concordância por trecho.
    """
    analise = get_object_or_404(AnaliseEmenda, id=analise_id)
    perguntas_qs = PerguntaPlataforma.objects.filter(ativo=True).order_by("etapa_numero", "ordem")
    perguntas_finais = _preparar_perguntas_finais(perguntas_qs)
    usuario = request.user if request.user.is_authenticated else None

    if request.method == "POST" and "enviar_questionario_final" in request.POST:
        analise.resposta_questionario = _extrair_respostas_questionario(request.POST)
        if usuario and not analise.usuario:
            analise.usuario = usuario
        analise.save(update_fields=["resposta_questionario", "usuario"])

        request.session["fluxo_concluido"] = True
        for k in [
            "questoes_sessao_ids",
            "respondidas_ids",
            "termo_aceito",
            "uuid_auditor",
            "chave_unica",
            "ultima_analise_id",
        ]:
            request.session.pop(k, None)

        return redirect("core:agradecimento")

    resultado_dict = analise.resultado_json if isinstance(analise.resultado_json, dict) else {}
    p_jabuti = float(resultado_dict.get("norma_jabuti") or 0.0)
    p_saudavel = float(resultado_dict.get("norma_saudavel") or 0.0)
    classificacao_final = resultado_dict.get("classificacao_final") or ""
    prob_maxima = max(p_jabuti, p_saudavel)

    return render(
        request,
        "core/resultado_analise.html",
        {
            "analise": analise,
            "resultado_json": resultado_dict,
            "rotulo_risco": _rotulo_risco_jabuti(p_jabuti, classificacao_final),
            "faixa_confianca": _classificar_faixa_confianca(prob_maxima),
            "eixos_cabecalho": EIXOS_NORMATIVOS_CONFIG,
            "linhas_eixos": _construir_linhas_eixos(resultado_dict),
            "perguntas_finais": perguntas_finais,
            "chave_unica": request.session.get("chave_unica") or analise.chave_unica,
        },
    )