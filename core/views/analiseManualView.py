# import random

# from django.shortcuts import get_object_or_404, redirect, render

# from ..models import (
#     ApresentacaoPlataforma,
#     ConfiguracaoAplicacao,
#     QuestaoControle,
#     RespostaAuditor,
# )
# from ..services.extracaoLegal import garantir_sessao_auditoria


# def analise_manual_view(request):
#     """Gerencia aceite de termo, chave de sessão e questões de controle antes da submissão."""
#     if request.GET.get("reset") == "1":
#         request.session.flush()
#         return redirect("core:analise_manual")

#     termo_aceito = request.session.get("termo_aceito", False)

#     if request.method == "POST" and "aceitar_termo" in request.POST:
#         request.session["termo_aceito"] = True
#         garantir_sessao_auditoria(request)
#         return redirect("core:analise_manual")

#     if not termo_aceito:
#         apresentacao = ApresentacaoPlataforma.objects.first()
#         return render(request, "core/termo_aceite.html", {"apresentacao": apresentacao})

#     usuario = request.user if request.user.is_authenticated else None
#     chave_unica_sessao = request.session.get("chave_unica")

#     if not chave_unica_sessao:
#         request.session.flush()
#         return redirect("core:analise_manual")

#     config = ConfiguracaoAplicacao.objects.filter(ativo=True).first()
#     limite_questoes = config.numero_questoes if config else 10
#     modo_selecao = config.modo_selecao if config else "ALEATORIO"
#     ordem_apresentacao = config.ordem_apresentacao if config else "ALEATORIO"

#     if "questoes_sessao_ids" not in request.session:
#         qs = QuestaoControle.objects.all()
#         if ordem_apresentacao == "TAMANHO_ASC":
#             qs = qs.order_by("tamanho_char", "id")
#         elif ordem_apresentacao == "TAMANHO_DESC":
#             qs = qs.order_by("-tamanho_char", "id")
#         else:
#             qs = qs.order_by("?")

#         all_ids = list(qs.values_list("id", flat=True))
#         if modo_selecao == "ALEATORIO":
#             random.shuffle(all_ids)

#         request.session["questoes_sessao_ids"] = all_ids[:limite_questoes]
#         request.session["respondidas_ids"] = []

#     session_ids = request.session["questoes_sessao_ids"]
#     respondidas_ids = request.session.get("respondidas_ids", [])
#     questoes_pendentes_ids = [qid for qid in session_ids if qid not in respondidas_ids]

#     if questoes_pendentes_ids:
#         questao_atual_id = questoes_pendentes_ids[0]
#         questao_atual = get_object_or_404(QuestaoControle, id=questao_atual_id)

#         if request.method == "POST" and "enviar_resposta_controle" in request.POST:
#             resposta_marcada = request.POST.get("resposta_marcada")
#             tempo_gasto = float(request.POST.get("tempo_resposta", 0))

#             RespostaAuditor.objects.create(
#                 chave_unica=chave_unica_sessao,
#                 usuario=usuario,
#                 questao=questao_atual,
#                 resposta_marcada=resposta_marcada,
#                 tempo_resposta_segundos=tempo_gasto,
#             )

#             respondidas_ids.append(questao_atual.id)
#             request.session["respondidas_ids"] = respondidas_ids
#             return redirect("core:analise_manual")

#         return render(
#             request,
#             "core/etapa_questoes_controle.html",
#             {
#                 "questao": questao_atual,
#                 "total": len(session_ids),
#                 "restantes": len(questoes_pendentes_ids),
#                 "chave_unica": chave_unica_sessao,
#             },
#         )

#     return redirect("core:submissao_emenda")

import json
import random

from django.shortcuts import get_object_or_404, redirect, render

from ..models import (
    ApresentacaoPlataforma,
    ConfiguracaoAplicacao,
    QuestaoControle,
    RespostaAuditor,
)
from ..services.extracaoLegal import garantir_sessao_auditoria


def _obter_resultado_dict(questao):
    raw = getattr(questao, "resultado_json", None)
    if isinstance(raw, dict):
        return raw if len(raw) > 0 else {}
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict) and len(parsed) > 0:
                return parsed
        except json.JSONDecodeError:
            pass
    return {}


def _tem_resultado_json_populado(questao):
    return bool(_obter_resultado_dict(questao))


def _classificacao_booleana(questao):
    """Converte `questao.classificacao` (ground truth) para True (jabuti), False ou None."""
    classif = getattr(questao, "classificacao", None)
    if isinstance(classif, bool):
        return classif
    if isinstance(classif, (int, float)):
        return bool(classif)
    if isinstance(classif, str):
        norm = classif.strip().lower()
        if norm in {"true", "1", "sim", "jabuti", "norma_jabuti", "jabuti legislativo"}:
            return True
        if norm in {
            "false",
            "0",
            "nao",
            "não",
            "saudavel",
            "saudável",
            "norma_saudavel",
            "norma_saudável",
            "nao_jabuti",
            "não_jabuti",
        }:
            return False
    return None


def _extrair_prob_jabuti(resultado):
    if not isinstance(resultado, dict):
        return None
    if resultado.get("norma_jabuti") is not None:
        try:
            return float(resultado["norma_jabuti"])
        except (TypeError, ValueError):
            pass
    diag = resultado.get("diagnostico_bert_detalhado")
    if isinstance(diag, dict) and isinstance(diag.get("diagnostico_bert"), dict):
        probs = diag["diagnostico_bert"].get("probabilidades")
        if isinstance(probs, dict) and probs.get("jabuti") is not None:
            try:
                return float(probs["jabuti"])
            except (TypeError, ValueError):
                pass
    return None


def _extrair_classificacao_bert(resultado):
    raw = ""
    diag = resultado.get("diagnostico_bert_detalhado")
    if isinstance(diag, dict) and isinstance(diag.get("diagnostico_bert"), dict):
        raw = str(diag["diagnostico_bert"].get("classificacao") or "").strip()
    if not raw:
        raw = str(resultado.get("classificacao_final") or "").strip()

    norm = raw.lower()
    if norm == "norma_jabuti":
        return "norma_jabuti (Jabuti)"
    if norm == "norma_saudavel":
        return "norma_saudavel (Não é Jabuti)"
    return raw or "Não informada"


def _escala_cinco_niveis_risco(prob_jabuti, classif_bert):
    """
    Escala de 5 níveis de risco de jabuti legislativo:
    Muito Baixo · Baixo · Moderado · Alto · Muito Alto
    """
    if prob_jabuti is not None:
        if prob_jabuti < 0.20:
            return "Muito Baixo risco de jabuti legislativo"
        if prob_jabuti < 0.40:
            return "Baixo risco de jabuti legislativo"
        if prob_jabuti < 0.60:
            return "Moderado risco de jabuti legislativo"
        if prob_jabuti < 0.80:
            return "Alto risco de jabuti legislativo"
        return "Muito Alto risco de jabuti legislativo"

    if "norma_jabuti" in classif_bert.lower():
        return "Alto risco de jabuti legislativo"
    if "norma_saudavel" in classif_bert.lower():
        return "Baixo risco de jabuti legislativo"
    return "Moderado risco de jabuti legislativo"


def _modelo_errou_jabuti(questao):
    """Retorna True quando ground truth é True (jabuti) e o modelo não previu jabuti."""
    if _classificacao_booleana(questao) is not True:
        return False
    resultado = _obter_resultado_dict(questao)
    if not resultado:
        return False
    prob = _extrair_prob_jabuti(resultado)
    if prob is not None:
        return prob < 0.5
    return str(resultado.get("classificacao_final") or "").strip().lower() != "norma_jabuti"


def _montar_dados_modelo(questao):
    resultado = _obter_resultado_dict(questao)
    if not resultado:
        return None
    prob_jabuti = _extrair_prob_jabuti(resultado)
    classif_bert = _extrair_classificacao_bert(resultado)
    rotulo_risco = _escala_cinco_niveis_risco(prob_jabuti, classif_bert)
    parecer = str(resultado.get("resposta_parecer") or "").strip()
    nivel_confianca = str(resultado.get("nivel_confianca") or "").strip()
    return {
        "classificacao_bert": classif_bert,
        "rotulo_risco": rotulo_risco,
        "nivel_confianca": nivel_confianca,
        "prob_jabuti": prob_jabuti,
        "parecer": parecer,
    }


def _selecionar_ids_questoes(qs, limite, modo_selecao):
    """
    Seleciona questões com `resultado_json` populado, garantindo quando possível:
    - ao menos 1 questão com ground truth True onde o modelo errou;
    - ao menos 1 questão com ground truth True e ao menos 1 com ground truth False.
    """
    if limite <= 0:
        return []

    elegiveis = [q for q in qs if _tem_resultado_json_populado(q)]
    if not elegiveis:
        return []

    com_erro = [q for q in elegiveis if _modelo_errou_jabuti(q)]
    grupo_true = [q for q in elegiveis if _classificacao_booleana(q) is True]
    grupo_false = [q for q in elegiveis if _classificacao_booleana(q) is False]

    if modo_selecao == "ALEATORIO":
        random.shuffle(com_erro)
        random.shuffle(grupo_true)
        random.shuffle(grupo_false)

    selecionadas = []
    usados = set()

    def _add(item):
        if item and item.id not in usados and len(selecionadas) < limite:
            selecionadas.append(item)
            usados.add(item.id)
            return True
        return False

    for q in com_erro:
        if _add(q):
            break

    tem_true = any(_classificacao_booleana(q) is True for q in selecionadas)
    tem_false = any(_classificacao_booleana(q) is False for q in selecionadas)

    if not tem_true:
        for q in grupo_true:
            if _add(q):
                tem_true = True
                break

    if not tem_false:
        for q in grupo_false:
            if _add(q):
                tem_false = True
                break

    if limite >= 2:
        if not tem_true:
            for q in grupo_true:
                if _add(q):
                    break
        if not tem_false:
            for q in grupo_false:
                if _add(q):
                    break

    restantes = [q for q in elegiveis if q.id not in usados]
    if modo_selecao == "ALEATORIO":
        random.shuffle(restantes)

    for q in restantes:
        if len(selecionadas) >= limite:
            break
        _add(q)

    if modo_selecao == "ALEATORIO":
        random.shuffle(selecionadas)

    return [q.id for q in selecionadas]


def analise_manual_view(request):
    """Gerencia aceite de termo, chave de sessão e questões de controle antes da submissão."""
    if request.GET.get("reset") == "1":
        request.session.flush()
        return redirect("core:analise_manual")

    termo_aceito = request.session.get("termo_aceito", False)

    if request.method == "POST" and "aceitar_termo" in request.POST:
        request.session["termo_aceito"] = True
        garantir_sessao_auditoria(request)
        return redirect("core:analise_manual")

    if not termo_aceito:
        apresentacao = ApresentacaoPlataforma.objects.first()
        return render(request, "core/termo_aceite.html", {"apresentacao": apresentacao})

    usuario = request.user if request.user.is_authenticated else None
    chave_unica_sessao = request.session.get("chave_unica")

    if not chave_unica_sessao:
        request.session.flush()
        return redirect("core:analise_manual")

    config = ConfiguracaoAplicacao.objects.filter(ativo=True).first()
    limite_questoes = config.numero_questoes if config else 10
    modo_selecao = config.modo_selecao if config else "ALEATORIO"
    ordem_apresentacao = config.ordem_apresentacao if config else "ALEATORIO"

    if "questoes_sessao_ids" not in request.session:
        qs = QuestaoControle.objects.exclude(resultado_json__isnull=True)
        if ordem_apresentacao == "TAMANHO_ASC":
            qs = qs.order_by("tamanho_char", "id")
        elif ordem_apresentacao == "TAMANHO_DESC":
            qs = qs.order_by("-tamanho_char", "id")
        else:
            qs = qs.order_by("?")

        request.session["questoes_sessao_ids"] = _selecionar_ids_questoes(
            qs=qs,
            limite=limite_questoes,
            modo_selecao=modo_selecao,
        )
        request.session["respondidas_ids"] = []

    session_ids = request.session["questoes_sessao_ids"]
    respondidas_ids = request.session.get("respondidas_ids", [])
    questoes_pendentes_ids = [qid for qid in session_ids if qid not in respondidas_ids]

    if questoes_pendentes_ids:
        questao_atual_id = questoes_pendentes_ids[0]
        questao_atual = get_object_or_404(QuestaoControle, id=questao_atual_id)
        dados_modelo = _montar_dados_modelo(questao_atual)

        if request.method == "POST" and "enviar_resposta_controle" in request.POST:
            resposta_marcada = request.POST.get("resposta_marcada")
            tempo_gasto = float(request.POST.get("tempo_resposta", 0))

            RespostaAuditor.objects.create(
                chave_unica=chave_unica_sessao,
                usuario=usuario,
                questao=questao_atual,
                resposta_marcada=resposta_marcada,
                tempo_resposta_segundos=tempo_gasto,
            )

            respondidas_ids.append(questao_atual.id)
            request.session["respondidas_ids"] = respondidas_ids
            return redirect("core:analise_manual")

        return render(
            request,
            "core/etapa_questoes_controle.html",
            {
                "questao": questao_atual,
                "justificativa_legislador": (questao_atual.mp_motivacao or "").strip(),
                "dados_modelo": dados_modelo,
                "total": len(session_ids),
                "restantes": len(questoes_pendentes_ids),
                "chave_unica": chave_unica_sessao,
            },
        )

    return redirect("core:submissao_emenda")