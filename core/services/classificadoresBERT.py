import os
import threading
from typing import Any

import numpy as np
import torch
from huggingface_hub import hf_hub_download
from transformers import AutoConfig, AutoModelForSequenceClassification, AutoTokenizer

from core.models import ConfiguracaoAplicacao

MAX_LEN = 512
MODELO_BASE_PORTUGUES = "neuralmind/bert-base-portuguese-cased"
REPO_EIXOS_PADRAO = os.environ.get(
    "BERT_EIXOS_REPO", "freddutra/bertimbau-efeito-norma"
)
REPO_JABUTI_PADRAO = os.environ.get(
    "BERT_JABUTI_REPO", "freddutra/legal-bertimbau-detector-jabutis"
)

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

_CACHE_LOCK = threading.Lock()

_BERT_JABUTI_CACHE: dict[str, Any] = {
    "tokenizer": None,
    "model": None,
    "repo_id": None,
    "device": None,
}

_BERT_EIXOS_CACHE: dict[str, Any] = {
    "classifier": None,
    "repo_id": None,
}


def _obter_hf_token() -> str | None:
    config = ConfiguracaoAplicacao.objects.filter(ativo=True).first()
    if config and getattr(config, "huggingface_api_key", None):
        return config.huggingface_api_key
    return os.environ.get("HUGGINGFACE_TOKEN")


def _obter_device() -> torch.device:
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def _carregar_tokenizer_hf(repo_id: str, hf_token: str | None):
    kwargs: dict[str, Any] = {"token": hf_token} if hf_token else {}
    try:
        return AutoTokenizer.from_pretrained(repo_id, **kwargs)
    except Exception:
        try:
            return AutoTokenizer.from_pretrained(repo_id, use_fast=False, **kwargs)
        except Exception:
            return AutoTokenizer.from_pretrained(MODELO_BASE_PORTUGUES, **kwargs)


def _carregar_modelo_classificacao_hf(
    repo_id: str,
    hf_token: str | None,
    device: torch.device,
    num_labels: int | None = None,
    problem_type: str | None = None,
    pt_filename: str | None = None,
):
    kwargs: dict[str, Any] = {"token": hf_token} if hf_token else {}
    extra_cfg: dict[str, Any] = {}
    if num_labels is not None:
        extra_cfg["num_labels"] = num_labels
    if problem_type is not None:
        extra_cfg["problem_type"] = problem_type

    try:
        model = AutoModelForSequenceClassification.from_pretrained(
            repo_id,
            **extra_cfg,
            **kwargs,
        )
        model.to(device)
        model.eval()
        return model
    except Exception:
        if not pt_filename:
            raise

        pt_local_path = hf_hub_download(
            repo_id=repo_id,
            filename=pt_filename,
            token=hf_token,
        )
        config = AutoConfig.from_pretrained(
            MODELO_BASE_PORTUGUES,
            num_labels=num_labels if num_labels is not None else 2,
            **({"problem_type": problem_type} if problem_type else {}),
        )
        model = AutoModelForSequenceClassification.from_config(config)
        raw = torch.load(pt_local_path, map_location=device)
        state_dict = (
            raw["state_dict"] if isinstance(raw, dict) and "state_dict" in raw else raw
        )
        state_dict = {k.removeprefix("model."): v for k, v in state_dict.items()}
        model.load_state_dict(state_dict, strict=False)
        model.to(device)
        model.eval()
        return model


class ClassificadorEixosBERT:
    def __init__(
        self,
        repo_id: str = REPO_EIXOS_PADRAO,
        limiar: float | np.ndarray = 0.50,
        pt_filename: str | None = os.environ.get("BERT_EIXOS_PT_FILE"),
    ):
        self.repo_id = repo_id
        self.device = _obter_device()
        hf_token = _obter_hf_token()

        self.tokenizer = _carregar_tokenizer_hf(repo_id, hf_token)
        self.model = _carregar_modelo_classificacao_hf(
            repo_id=repo_id,
            hf_token=hf_token,
            device=self.device,
            num_labels=len(COLUNAS_EIXOS),
            problem_type="multi_label_classification",
            pt_filename=pt_filename,
        )

        if np.ndim(limiar) == 0:
            self.limiares = np.full(len(COLUNAS_EIXOS), float(limiar), dtype=np.float32)
        else:
            self.limiares = np.asarray(limiar, dtype=np.float32)

    @torch.no_grad()
    def classificar(self, texto: str) -> dict[str, dict[str, float | int]]:
        enc = self.tokenizer(
            texto,
            truncation=True,
            max_length=MAX_LEN,
            padding=True,
            return_tensors="pt",
        ).to(self.device)

        if self.device.type == "cuda":
            with torch.amp.autocast("cuda", enabled=True):
                logits = self.model(**enc).logits
        else:
            logits = self.model(**enc).logits

        probs = torch.sigmoid(logits).squeeze(0).cpu().numpy()

        resultado: dict[str, dict[str, float | int]] = {}
        for j, eixo in enumerate(COLUNAS_EIXOS):
            prob = float(probs[j])
            pred = int(prob >= self.limiares[j])
            resultado[eixo] = {
                "pred": pred,
                "prob": round(prob, 4),
                "limiar": round(float(self.limiares[j]), 3),
            }
        return resultado

    def eixos_ativos(self, texto: str) -> list[str]:
        res = self.classificar(texto)
        return [eixo for eixo, info in res.items() if info["pred"] == 1]


def carregar_classificador_eixos(
    repo_id: str = REPO_EIXOS_PADRAO,
    limiar: float = 0.50,
) -> ClassificadorEixosBERT:
    if (
        _BERT_EIXOS_CACHE["classifier"] is None
        or _BERT_EIXOS_CACHE["repo_id"] != repo_id
    ):
        with _CACHE_LOCK:
            if (
                _BERT_EIXOS_CACHE["classifier"] is None
                or _BERT_EIXOS_CACHE["repo_id"] != repo_id
            ):
                _BERT_EIXOS_CACHE["classifier"] = ClassificadorEixosBERT(
                    repo_id=repo_id,
                    limiar=limiar,
                )
                _BERT_EIXOS_CACHE["repo_id"] = repo_id

    return _BERT_EIXOS_CACHE["classifier"]


def anotar_fracoes_com_eixos(
    fracoes: list[dict[str, Any]],
    repo_id: str = REPO_EIXOS_PADRAO,
) -> list[dict[str, Any]]:
    if not fracoes:
        return []

    clf_eixos = carregar_classificador_eixos(repo_id=repo_id)
    blocos_anotados: list[dict[str, Any]] = []

    for fracao in fracoes:
        eixos_dict = clf_eixos.classificar(fracao["item_alvo"])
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
    device = _obter_device()

    if (
        _BERT_JABUTI_CACHE["model"] is None
        or _BERT_JABUTI_CACHE["repo_id"] != repo_id
        or _BERT_JABUTI_CACHE["device"] != device
    ):
        with _CACHE_LOCK:
            if (
                _BERT_JABUTI_CACHE["model"] is None
                or _BERT_JABUTI_CACHE["repo_id"] != repo_id
                or _BERT_JABUTI_CACHE["device"] != device
            ):
                hf_token = _obter_hf_token()
                tokenizer = _carregar_tokenizer_hf(repo_id, hf_token)
                model = _carregar_modelo_classificacao_hf(
                    repo_id=repo_id,
                    hf_token=hf_token,
                    device=device,
                    num_labels=2,
                    pt_filename=os.environ.get("BERT_JABUTI_PT_FILE"),
                )

                _BERT_JABUTI_CACHE["tokenizer"] = tokenizer
                _BERT_JABUTI_CACHE["model"] = model
                _BERT_JABUTI_CACHE["repo_id"] = repo_id
                _BERT_JABUTI_CACHE["device"] = device

    return (
        _BERT_JABUTI_CACHE["tokenizer"],
        _BERT_JABUTI_CACHE["model"],
        _BERT_JABUTI_CACHE["device"],
    )


def diagnosticar_bert_jabuti(
    corpo_texto: str,
    justificacao_texto: str,
    texto_plano_completo: str,
    repo_id: str = REPO_JABUTI_PADRAO,
) -> dict[str, Any]:
    tokenizer_jabuti, model_jabuti, device_jabuti = _carregar_bert_jabuti(
        repo_id=repo_id
    )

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

    with torch.no_grad():
        outputs = model_jabuti(**inputs)
        probs = torch.softmax(outputs.logits, dim=1).squeeze().tolist()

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