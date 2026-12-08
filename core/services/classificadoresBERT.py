# import os
# from pathlib import Path
# from typing import Any

# import numpy as np
# import torch
# from transformers import AutoModelForSequenceClassification, AutoTokenizer

# from core.models import ConfiguracaoAplicacao

# MAX_LEN = 512
# MODEL_EIXOS_BASE = "neuralmind/bert-base-portuguese-cased"
# PASTA_CKPT_EIXOS = Path(os.environ.get("BERT_EIXOS_CKPT", "modelo_sentimento"))
# REPO_JABUTI_PADRAO = "freddutra/legal-bertimbau-detector-jabutis"

# COLUNAS_EIXOS = [
#     "aumento_custos_publicos",
#     "reducao_receita",
#     "cargos_estrutura",
#     "competencias",
#     "obrigacao_particulares",
#     "regras_orcamentarias_financeiras",
#     "bem_direito_coletivo",
#     "favorecimento_grupo_especifico",
#     "normas_trabalhistas_previdenciarias_coletivas",
# ]

# _BERT_JABUTI_CACHE = {
#     "tokenizer": None,
#     "model": None,
#     "repo_id": None,
# }

# _BERT_EIXOS_CACHE = {
#     "classifier": None,
#     "ckpt_path": None,
# }


# class ClassificadorEixosBERT:
#     def __init__(self, pasta_ckpt: Path = PASTA_CKPT_EIXOS, limiar: float | np.ndarray = 0.50):
#         self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
#         tok_dir = Path(pasta_ckpt) / "tokenizer"
#         ckpt_path = Path(pasta_ckpt) / "modelo.pt"

#         self.tokenizer = AutoTokenizer.from_pretrained(
#             str(tok_dir) if tok_dir.exists() else MODEL_EIXOS_BASE
#         )
#         self.model = AutoModelForSequenceClassification.from_pretrained(
#             MODEL_EIXOS_BASE,
#             num_labels=len(COLUNAS_EIXOS),
#             problem_type="multi_label_classification",
#         ).to(self.device)

#         if ckpt_path.exists():
#             state_dict = torch.load(ckpt_path, map_location=self.device)
#             self.model.load_state_dict(state_dict)

#         self.model.eval()

#         if np.ndim(limiar) == 0:
#             self.limiares = np.full(len(COLUNAS_EIXOS), float(limiar), dtype=np.float32)
#         else:
#             self.limiares = np.asarray(limiar, dtype=np.float32)

#     @torch.no_grad()
#     def classificar(self, texto: str) -> dict[str, dict[str, float | int]]:
#         enc = self.tokenizer(
#             texto,
#             truncation=True,
#             max_length=MAX_LEN,
#             padding=True,
#             return_tensors="pt",
#         ).to(self.device)

#         with torch.amp.autocast("cuda", enabled=(self.device.type == "cuda")):
#             logits = self.model(**enc).logits
#             probs = torch.sigmoid(logits).squeeze(0).cpu().numpy()

#         resultado: dict[str, dict[str, float | int]] = {}
#         for j, eixo in enumerate(COLUNAS_EIXOS):
#             prob = float(probs[j])
#             pred = int(prob >= self.limiares[j])
#             resultado[eixo] = {
#                 "pred": pred,
#                 "prob": round(prob, 4),
#                 "limiar": round(float(self.limiares[j]), 3),
#             }
#         return resultado

#     def eixos_ativos(self, texto: str) -> list[str]:
#         res = self.classificar(texto)
#         return [eixo for eixo, info in res.items() if info["pred"] == 1]


# def carregar_classificador_eixos(
#     pasta_ckpt: Path = PASTA_CKPT_EIXOS, limiar: float = 0.50
# ) -> ClassificadorEixosBERT:
#     ckpt_str = str(Path(pasta_ckpt).resolve())
#     if _BERT_EIXOS_CACHE["classifier"] is None or _BERT_EIXOS_CACHE["ckpt_path"] != ckpt_str:
#         _BERT_EIXOS_CACHE["classifier"] = ClassificadorEixosBERT(
#             pasta_ckpt=Path(pasta_ckpt), limiar=limiar
#         )
#         _BERT_EIXOS_CACHE["ckpt_path"] = ckpt_str
#     return _BERT_EIXOS_CACHE["classifier"]


# def anotar_fracoes_com_eixos(fracoes: list[dict[str, Any]]) -> list[dict[str, Any]]:
#     clf_eixos = carregar_classificador_eixos()
#     blocos_anotados: list[dict[str, Any]] = []

#     for fracao in fracoes:
#         eixos_dict = clf_eixos.classificar(fracao["item_alvo"])
#         ativos = [eixo for eixo, info in eixos_dict.items() if info["pred"] == 1]
#         blocos_anotados.append(
#             {
#                 **fracao,
#                 "eixos_ativos": ativos,
#                 "eixos": eixos_dict,
#             }
#         )

#     return blocos_anotados


# def _carregar_bert_jabuti(repo_id: str = REPO_JABUTI_PADRAO):
#     device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

#     if _BERT_JABUTI_CACHE["model"] is None or _BERT_JABUTI_CACHE["repo_id"] != repo_id:
#         config = ConfiguracaoAplicacao.objects.filter(ativo=True).first()
#         hf_token = (
#             config.huggingface_api_key
#             if config and config.huggingface_api_key
#             else os.environ.get("HUGGINGFACE_TOKEN")
#         )
#         kwargs = {"token": hf_token} if hf_token else {}

#         tokenizer = AutoTokenizer.from_pretrained(repo_id, **kwargs)
#         model = AutoModelForSequenceClassification.from_pretrained(repo_id, **kwargs)
#         model.to(device)
#         model.eval()

#         _BERT_JABUTI_CACHE["tokenizer"] = tokenizer
#         _BERT_JABUTI_CACHE["model"] = model
#         _BERT_JABUTI_CACHE["repo_id"] = repo_id

#     return _BERT_JABUTI_CACHE["tokenizer"], _BERT_JABUTI_CACHE["model"], device


# def diagnosticar_bert_jabuti(
#     corpo_texto: str,
#     justificacao_texto: str,
#     texto_plano_completo: str,
#     repo_id: str = REPO_JABUTI_PADRAO,
# ) -> dict[str, Any]:
#     tokenizer_jabuti, model_jabuti, device_jabuti = _carregar_bert_jabuti(repo_id=repo_id)

#     texto_para_jabuti = justificacao_texto or corpo_texto or texto_plano_completo
#     palavras = texto_para_jabuti.split()
#     if len(palavras) > 350:
#         texto_para_jabuti = " ".join(palavras[:250]) + " " + " ".join(palavras[-100:])

#     inputs = tokenizer_jabuti(
#         texto_para_jabuti,
#         truncation=True,
#         max_length=MAX_LEN,
#         padding="max_length",
#         return_tensors="pt",
#     )
#     inputs = {k: v.to(device_jabuti) for k, v in inputs.items()}

#     with torch.no_grad():
#         outputs = model_jabuti(**inputs)
#         probs = torch.softmax(outputs.logits, dim=1).squeeze().tolist()

#     p_saudavel = round(float(probs[0]), 4)
#     p_jabuti = round(float(probs[1]), 4)

#     is_jabuti = p_jabuti >= 0.5
#     confianca_valor = p_jabuti if is_jabuti else p_saudavel

#     if confianca_valor >= 0.80:
#         nivel_confianca = "Alta"
#     elif confianca_valor >= 0.65:
#         nivel_confianca = "Média"
#     else:
#         nivel_confianca = "Baixa"

#     classificacao_str = "norma_jabuti" if is_jabuti else "norma_saudavel"

#     diagnostico_detalhado = {
#         "diagnostico_bert": {
#             "classificacao": classificacao_str,
#             "probabilidades": {
#                 "saudavel": p_saudavel,
#                 "jabuti": p_jabuti,
#             },
#             "nivel_confianca": nivel_confianca,
#         }
#     }

#     return {
#         "p_saudavel": p_saudavel,
#         "p_jabuti": p_jabuti,
#         "classificacao_final": classificacao_str,
#         "nivel_confianca": nivel_confianca,
#         "diagnostico_bert_detalhado": diagnostico_detalhado,
#     }

import gc
import os
from pathlib import Path
from typing import Any

import numpy as np
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from core.models import ConfiguracaoAplicacao

MAX_LEN = 512
MODEL_EIXOS_BASE = "neuralmind/bert-base-portuguese-cased"
PASTA_CKPT_EIXOS = Path(os.environ.get("BERT_EIXOS_CKPT", "modelo_sentimento"))
REPO_JABUTI_PADRAO = "freddutra/legal-bertimbau-detector-jabutis"

COLUNAS_EIXOS = [
    "aumento_custos_publicos",
    "reducao_receita",
    "cargos_estrutura",
    "competencias",
    "obrigacao_particulares",
    "regras_orcamentarias_financeiras",
    "bem_direito_coletivo",
    "favorecimento_grupo_especifico",
    "normas_trabalhistas_previdenciarias_coletivas",
]

_BERT_JABUTI_CACHE = {
    "tokenizer": None,
    "model": None,
    "repo_id": None,
}

_BERT_EIXOS_CACHE = {
    "classifier": None,
    "ckpt_path": None,
}


def _obter_hf_token() -> str:
    try:
        config = ConfiguracaoAplicacao.objects.filter(ativo=True).first()
        if config and getattr(config, "huggingface_api_key", None):
            token_db = str(config.huggingface_api_key).strip()
            if token_db:
                return token_db
    except Exception:
        pass

    for env_var in ("HF_TOKEN", "HUGGINGFACE_HUB_TOKEN", "HUGGINGFACE_TOKEN"):
        valor = os.environ.get(env_var, "").strip()
        if valor:
            return valor
    return ""


def _from_pretrained_com_cache(loader_cls, pretrained_id: str, **kwargs):
    """Tenta carregar do cache local sem rede; se não houver cache, busca no Hub."""
    try:
        return loader_cls.from_pretrained(pretrained_id, local_files_only=True, **kwargs)
    except Exception:
        return loader_cls.from_pretrained(pretrained_id, local_files_only=False, **kwargs)


class ClassificadorEixosBERT:
    def __init__(self, pasta_ckpt: Path = PASTA_CKPT_EIXOS, limiar: float | np.ndarray = 0.50):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        tok_dir = Path(pasta_ckpt) / "tokenizer"
        ckpt_path = Path(pasta_ckpt) / "modelo.pt"
        hf_token = _obter_hf_token()
        token_kwargs = {"token": hf_token} if hf_token else {}

        if tok_dir.exists():
            self.tokenizer = AutoTokenizer.from_pretrained(str(tok_dir), local_files_only=True)
        else:
            self.tokenizer = _from_pretrained_com_cache(
                AutoTokenizer, MODEL_EIXOS_BASE, **token_kwargs
            )

        self.model = _from_pretrained_com_cache(
            AutoModelForSequenceClassification,
            MODEL_EIXOS_BASE,
            num_labels=len(COLUNAS_EIXOS),
            problem_type="multi_label_classification",
            **token_kwargs,
        ).to(self.device)

        if ckpt_path.exists():
            state_dict = torch.load(ckpt_path, map_location=self.device)
            self.model.load_state_dict(state_dict)
            del state_dict

        self.model.eval()

        if np.ndim(limiar) == 0:
            self.limiares = np.full(len(COLUNAS_EIXOS), float(limiar), dtype=np.float32)
        else:
            self.limiares = np.asarray(limiar, dtype=np.float32)

    def _formatar_probs(self, probs_linha: np.ndarray) -> dict[str, dict[str, float | int]]:
        resultado: dict[str, dict[str, float | int]] = {}
        for j, eixo in enumerate(COLUNAS_EIXOS):
            prob = float(probs_linha[j])
            pred = int(prob >= self.limiares[j])
            resultado[eixo] = {
                "pred": pred,
                "prob": round(prob, 4),
                "limiar": round(float(self.limiares[j]), 3),
            }
        return resultado

    @torch.inference_mode()
    def classificar(self, texto: str) -> dict[str, dict[str, float | int]]:
        enc = self.tokenizer(
            texto,
            truncation=True,
            max_length=MAX_LEN,
            padding=True,
            return_tensors="pt",
        ).to(self.device)

        with torch.amp.autocast("cuda", enabled=(self.device.type == "cuda")):
            logits = self.model(**enc).logits
            probs = torch.sigmoid(logits).squeeze(0).cpu().numpy()

        del enc, logits
        return self._formatar_probs(probs)

    @torch.inference_mode()
    def classificar_lote(
        self, textos: list[str], batch_size: int = 4
    ) -> list[dict[str, dict[str, float | int]]]:
        if not textos:
            return []

        resultados: list[dict[str, dict[str, float | int]]] = []
        for i in range(0, len(textos), batch_size):
            lote = textos[i : i + batch_size]
            enc = self.tokenizer(
                lote,
                truncation=True,
                max_length=MAX_LEN,
                padding=True,
                return_tensors="pt",
            ).to(self.device)

            with torch.amp.autocast("cuda", enabled=(self.device.type == "cuda")):
                logits = self.model(**enc).logits
                probs_lote = torch.sigmoid(logits).cpu().numpy()

            for linha in probs_lote:
                resultados.append(self._formatar_probs(linha))

            del enc, logits, probs_lote

        gc.collect()
        return resultados

    def eixos_ativos(self, texto: str) -> list[str]:
        res = self.classificar(texto)
        return [eixo for eixo, info in res.items() if info["pred"] == 1]


def carregar_classificador_eixos(
    pasta_ckpt: Path = PASTA_CKPT_EIXOS, limiar: float = 0.50
) -> ClassificadorEixosBERT:
    ckpt_str = str(Path(pasta_ckpt).resolve())
    if _BERT_EIXOS_CACHE["classifier"] is None or _BERT_EIXOS_CACHE["ckpt_path"] != ckpt_str:
        _BERT_EIXOS_CACHE["classifier"] = ClassificadorEixosBERT(
            pasta_ckpt=Path(pasta_ckpt), limiar=limiar
        )
        _BERT_EIXOS_CACHE["ckpt_path"] = ckpt_str
    return _BERT_EIXOS_CACHE["classifier"]


def anotar_fracoes_com_eixos(
    fracoes: list[dict[str, Any]], batch_size: int = 4
) -> list[dict[str, Any]]:
    if not fracoes:
        return []

    clf_eixos = carregar_classificador_eixos()
    textos = [fracao["item_alvo"] for fracao in fracoes]
    eixos_por_fracao = clf_eixos.classificar_lote(textos, batch_size=batch_size)

    blocos_anotados: list[dict[str, Any]] = []
    for fracao, eixos_dict in zip(fracoes, eixos_por_fracao):
        ativos = [eixo for eixo, info in eixos_dict.items() if info["pred"] == 1]
        blocos_anotados.append(
            {
                **fracao,
                "eixos_ativos": ativos,
                "eixos": eixos_dict,
            }
        )

    return blocos_anotados


def _carregar_bert_jabuti(repo_id: str = REPO_JABUTI_PADRAO):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    if _BERT_JABUTI_CACHE["model"] is None or _BERT_JABUTI_CACHE["repo_id"] != repo_id:
        hf_token = _obter_hf_token()
        kwargs = {"token": hf_token} if hf_token else {}

        tokenizer = _from_pretrained_com_cache(AutoTokenizer, repo_id, **kwargs)
        model = _from_pretrained_com_cache(
            AutoModelForSequenceClassification, repo_id, **kwargs
        )
        model.to(device)
        model.eval()

        _BERT_JABUTI_CACHE["tokenizer"] = tokenizer
        _BERT_JABUTI_CACHE["model"] = model
        _BERT_JABUTI_CACHE["repo_id"] = repo_id

    return _BERT_JABUTI_CACHE["tokenizer"], _BERT_JABUTI_CACHE["model"], device


@torch.inference_mode()
def diagnosticar_bert_jabuti(
    corpo_texto: str,
    justificacao_texto: str,
    texto_plano_completo: str,
    repo_id: str = REPO_JABUTI_PADRAO,
) -> dict[str, Any]:
    tokenizer_jabuti, model_jabuti, device_jabuti = _carregar_bert_jabuti(repo_id=repo_id)

    texto_para_jabuti = justificacao_texto or corpo_texto or texto_plano_completo
    palavras = texto_para_jabuti.split()
    if len(palavras) > 350:
        texto_para_jabuti = " ".join(palavras[:250]) + " " + " ".join(palavras[-100:])

    inputs = tokenizer_jabuti(
        texto_para_jabuti,
        truncation=True,
        max_length=MAX_LEN,
        padding=True,
        return_tensors="pt",
    )
    inputs = {k: v.to(device_jabuti) for k, v in inputs.items()}

    outputs = model_jabuti(**inputs)
    probs = torch.softmax(outputs.logits, dim=1).squeeze().tolist()

    del inputs, outputs

    p_saudavel = round(float(probs[0]), 4)
    p_jabuti = round(float(probs[1]), 4)

    is_jabuti = p_jabuti >= 0.5
    confianca_valor = p_jabuti if is_jabuti else p_saudavel

    if confianca_valor >= 0.80:
        nivel_confianca = "Alta"
    elif confianca_valor >= 0.65:
        nivel_confianca = "Média"
    else:
        nivel_confianca = "Baixa"

    classificacao_str = "norma_jabuti" if is_jabuti else "norma_saudavel"

    diagnostico_detalhado = {
        "diagnostico_bert": {
            "classificacao": classificacao_str,
            "probabilidades": {
                "saudavel": p_saudavel,
                "jabuti": p_jabuti,
            },
            "nivel_confianca": nivel_confianca,
        }
    }

    return {
        "p_saudavel": p_saudavel,
        "p_jabuti": p_jabuti,
        "classificacao_final": classificacao_str,
        "nivel_confianca": nivel_confianca,
        "diagnostico_bert_detalhado": diagnostico_detalhado,
    }