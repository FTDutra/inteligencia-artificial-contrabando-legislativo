import hashlib
import html
import re
import uuid
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from django.utils import timezone
from pypdf import PdfReader


def garantir_sessao_auditoria(request):
    """Garante chave única e UUID na sessão após aceite do termo."""
    if not request.session.get("uuid_auditor"):
        request.session["uuid_auditor"] = str(uuid.uuid4())

    if not request.session.get("chave_unica"):
        base_str = f"auditoria-{timezone.now().timestamp()}-{uuid.uuid4()}"
        request.session["chave_unica"] = hashlib.sha256(
            base_str.encode("utf-8")
        ).hexdigest()[:12]

    return request.session["chave_unica"]

def sanitizar_texto(texto):
    """Sanitiza texto mantendo pontuação básica e quebras de linha."""
    texto_escapado = html.escape(texto or "")
    sanitizado = re.sub(
        r"[^\w\s\.,;:!?()\/\-\n–—áàâãéêíóôõúüçÁÀÂÃÉÊÍÓÔÕÚÜÇ]",
        "",
        texto_escapado,
    )
    return sanitizado.strip()


def extrair_corpo_e_justificacao_pdf(pdf_file):
    """
    Extrai o texto do PDF e separa em:
    - corpo: trecho anterior à seção de justificativa/justificação/motivação
    - justificacao: trecho a partir da seção de justificativa/justificação/motivação
    """
    reader = PdfReader(pdf_file)
    paginas = []
    for pagina in reader.pages:
        t = pagina.extract_text()
        if t:
            paginas.append(t)

    texto_completo = "\n".join(paginas)
    texto_lower = texto_completo.lower()

    padrao = re.search(r"(justificativa|justificação|motivação)", texto_lower)
    if padrao:
        idx = padrao.start()
        corpo_bruto = texto_completo[:idx]
        justificacao_bruta = texto_completo[idx:]
    else:
        corpo_bruto = texto_completo
        justificacao_bruta = ""

    return {
        "corpo": sanitizar_texto(corpo_bruto),
        "justificacao": sanitizar_texto(justificacao_bruta),
        "corpo_lower": sanitizar_texto(corpo_bruto.lower()),
        "justificacao_lower": sanitizar_texto(justificacao_bruta.lower()),
    }


def raspar_dados_lei_mp(url):
    """Extrai número da proposição/lei e ementa de URL oficial (.leg.br ou .gov.br)."""
    parsed_url = urlparse(url)
    domain = parsed_url.netloc.lower()
    if not (domain.endswith(".leg.br") or domain.endswith(".gov.br")):
        raise ValueError(
            "A URL informada deve pertencer a um domínio oficial (.leg.br ou .gov.br)."
        )

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
    }

    response = requests.get(url, headers=headers, timeout=15)
    if response.status_code != 200:
        raise RuntimeError(f"Erro ao acessar o portal (HTTP {response.status_code}).")

    soup = BeautifulSoup(response.content, "html.parser")

    texto_ementa = ""
    div_ementa = soup.find("div", class_=re.compile(r"sf-bloco-paragrafos-condensados"))
    if div_ementa:
        p_ementa = div_ementa.find("strong", string=re.compile(r"Ementa:", re.IGNORECASE))
        if p_ementa and p_ementa.parent:
            span_txt = p_ementa.parent.find("span")
            if span_txt:
                texto_ementa = span_txt.get_text(strip=True)

    titulo_pagina = soup.find("title")
    numero_mp_encontrado = "Medida Provisória"
    if titulo_pagina:
        match_mp = re.search(
            r"MPV\s*\d+/\d+|MP\s*\d+/\d+|PL\s*\d+/\d+|PLP\s*\d+/\d+|\d+/\d+",
            titulo_pagina.get_text(),
            re.IGNORECASE,
        )
        if match_mp:
            numero_mp_encontrado = match_mp.group(0)

    return {
        "numero_mp": numero_mp_encontrado,
        "ementa": texto_ementa or "Ementa não localizada automaticamente na página.",
    }


def montar_payload_classificador(link_lei, dados_lei, secoes_pdf):
    """Monta o JSON estruturado com corpo e justificação para o classificador."""
    return {
        "link_lei": link_lei,
        "numero_proposicao": dados_lei.get("numero_mp", ""),
        "ementa": dados_lei.get("ementa", ""),
        "emenda": {
            "corpo": secoes_pdf["corpo"],
            "justificacao": secoes_pdf["justificacao"],
        },
        "normalizado_lowercase": {
            "corpo": secoes_pdf["corpo_lower"],
            "justificacao": secoes_pdf["justificacao_lower"],
        },
    }