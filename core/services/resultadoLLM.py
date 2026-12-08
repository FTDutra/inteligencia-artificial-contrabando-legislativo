import json
import os
import time
from typing import Any

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from core.models import AnaliseEmenda, ConfiguracaoAplicacao

_GEMINI_CLIENT_CACHE = {
    "client": None,
    "active_key": None,
}


class AnaliseAuditoriaSchema(BaseModel):
    resposta_parecer: str = Field(
        description=(
            "Texto fluido, humano e em tom jurídico-institucional explicando a coerência "
            "do diagnóstico emitido pelo modelo."
        )
    )
    resposta_resumo: str = Field(
        description="Resumo de 2 a 3 frases destacando os pontos essenciais do texto que motivaram a classificação."
    )


def extrair_corpo_e_justificacao(instancia: AnaliseEmenda) -> tuple[str, str]:
    """Recupera corpo e justificacao do payload_json, do campo emenda ou do texto bruto."""
    payload = getattr(instancia, "payload_json", None)
    if isinstance(payload, dict):
        emenda_obj = payload.get("emenda")
        if isinstance(emenda_obj, dict):
            return str(emenda_obj.get("corpo") or ""), str(emenda_obj.get("justificacao") or "")

    emenda_str = str(instancia.emenda or "").strip()
    if emenda_str.startswith("{"):
        try:
            parsed = json.loads(emenda_str)
            if isinstance(parsed, dict):
                return str(parsed.get("corpo") or ""), str(parsed.get("justificacao") or "")
        except Exception:
            pass

    return emenda_str, ""


def _obter_dados_banco_gemini():
    config = ConfiguracaoAplicacao.objects.filter(ativo=True).first()
    modelo_banco = "gemini-2.5-flash"
    chaves = []

    if config:
        if config.gemini_model_name:
            modelo_banco = config.gemini_model_name.strip()
        if config.llm_api_key_principal:
            chaves.append(config.llm_api_key_principal)
        if config.llm_api_key_reserva_1:
            chaves.append(config.llm_api_key_reserva_1)
        if config.llm_api_key_reserva_2:
            chaves.append(config.llm_api_key_reserva_2)

    if not chaves and os.environ.get("GEMINI_API_KEY"):
        chaves.append(os.environ.get("GEMINI_API_KEY"))

    if not chaves:
        raise ValueError(
            "Nenhuma chave de API da LLM (Gemini) foi configurada na base de dados ou ambiente."
        )

    return modelo_banco, chaves


def _gerar_com_multichaves_gemini(prompt: str, system_instruction: str):
    modelo_prioritario, chaves = _obter_dados_banco_gemini()

    modelos_candidatos = [modelo_prioritario]
    for m in ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-1.5-flash", "gemini-1.5-pro"]:
        if m not in modelos_candidatos:
            modelos_candidatos.append(m)

    ultimo_erro = None

    for modelo_atual in modelos_candidatos:
        for chave in chaves:
            os.environ["GEMINI_API_KEY"] = chave
            client = genai.Client()
            _GEMINI_CLIENT_CACHE["client"] = client
            _GEMINI_CLIENT_CACHE["active_key"] = chave

            for tentativa in range(1, 3):
                try:
                    response = client.models.generate_content(
                        model=modelo_atual,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            system_instruction=system_instruction,
                            temperature=0.1,
                            response_mime_type="application/json",
                            response_schema=AnaliseAuditoriaSchema,
                        ),
                    )
                    return response, modelo_atual
                except Exception as exc:
                    ultimo_erro = exc
                    erro_str = str(exc)
                    if "402" in erro_str or "RESOURCE_EXHAUSTED" in erro_str:
                        break
                    if "503" in erro_str or "UNAVAILABLE" in erro_str or "high demand" in erro_str:
                        if tentativa < 2:
                            time.sleep(2)
                    else:
                        break

    raise Exception(
        f"Todas as chaves e modelos de fallback do Gemini falharam. Último erro: {str(ultimo_erro)}"
    )


def gerar_parecer_gemini(
    instancia: AnaliseEmenda,
    corpo_texto: str,
    justificacao_texto: str,
    blocos_anotados: list[dict[str, Any]],
    diagnostico_bert_detalhado: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], str]:
    system_instruction = (
        "Você é um consultor jurídico sênior especializado em técnica legislativa e controle de "
        "constitucionalidade formal. Sua tarefa é analisar a pertinência temática (o nexo de "
        "afinidade lógica e material) entre a proposição principal (ementa) e a emenda apresentada "
        "(corpo e justificação), explicando o diagnóstico BERT e os eixos temáticos identificados por bloco.\n\n"
        "Diretrizes de redação fundamentais:\n"
        "1. **Foco Estrito em Pertinência Temática:** Concentre sua análise na conexão de assunto, "
        "matéria e objetivo institucional.\n"
        "2. **Tom Institucional:** Adote uma linguagem de parecer jurídico claro e fundamentado.\n"
        "3. **Assertividade e overclaims:** Evite garantias absolutas ou certezas. O modelo sugere "
        "tendências, não certezas."
    )

    resumo_blocos = [
        {
            "id_fracao": b["id_fracao"],
            "caminho": b["caminho"],
            "eixos_ativos": b["eixos_ativos"],
        }
        for b in blocos_anotados
    ]

    payload_classificador = {
        "link_lei": instancia.link_mp,
        "numero_proposicao": instancia.numero_mp,
        "ementa": instancia.ementa,
        "emenda": {
            "corpo": corpo_texto,
            "justificacao": justificacao_texto,
        },
        "blocos_eixos_ativos": resumo_blocos,
    }

    prompt = f"""
--- PROPOSIÇÃO LEGISLATIVA PRINCIPAL ---
EMENTA:
{instancia.ementa}

--- DADOS ESTRUTURADOS DA EMENDA (CORPO E JUSTIFICAÇÃO) ---
{json.dumps(payload_classificador, ensure_ascii=False, indent=2)}

--- RESULTADO DO MODELO DE AUDITORIA (BERT) ---
{json.dumps(diagnostico_bert_detalhado, ensure_ascii=False, indent=2)}

--- INSTRUÇÃO DE ANÁLISE ---
Elabore os campos solicitados avaliando a pertinência temática entre a ementa e a emenda.
"""

    response, modelo_utilizado = _gerar_com_multichaves_gemini(prompt, system_instruction)
    dados_llm = json.loads(response.text)
    return dados_llm, payload_classificador, modelo_utilizado