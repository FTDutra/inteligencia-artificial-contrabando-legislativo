import re
from typing import Any


def cortar_texto_ate_fundamentacao(texto_plano: str) -> str:
    """
    Recebe texto plano e interrompe quando encontra cabeçalho de
    FUNDAMENTAÇÃO / FUNDAMENTO / MOTIVAÇÃO / MOTIVO, retornando em caixa baixa.
    """
    if not texto_plano:
        return ""

    padrao_corte = re.compile(
        r"(?:^|\n)\s*(?:I+\s*[-–—.]\s*)?(?:fundamenta[cç][aã]o|fundamento|motiva[cç][aã]o|motivo)\s*(?:[:\-–—]|\n|$)",
        flags=re.IGNORECASE,
    )
    match_corte = padrao_corte.search(texto_plano)
    trecho = texto_plano[: match_corte.start()] if match_corte else texto_plano
    return trecho.lower().strip()


def limpar_ruido_legislativo(texto: str) -> str:
    """Remove numerações de processo, assinaturas, cabeçalhos e ruídos de formatação."""
    padroes_ruido = [
        r"sf/\d+\.\d+-\d+",
        r"\bad-[a-z]{2}\d{4}-\d+\b",
        r"mpv\s*\d+\s*coment[aá]riodestaque",
        r"\b\d{5}\b",
    ]
    limpo = (texto or "").lower()
    for padrao in padroes_ruido:
        limpo = re.sub(padrao, " ", limpo, flags=re.IGNORECASE)

    linhas_filtradas = []
    for linha in limpo.splitlines():
        l = linha.strip()
        if not l:
            continue

        if re.fullmatch(r"\d{1,3}", l):
            continue

        if re.match(r"^sala\s+da(?:s)?\s+comiss[aã]o(?:[eẽ]s)?\b.*$", l, flags=re.IGNORECASE):
            continue

        if re.match(
            r"^(?:senador(?:a)?|deputado(?:a)?)\s+[a-zà-ú]+(?:\s+[a-zà-ú]+){0,4}$",
            l,
            flags=re.IGNORECASE,
        ):
            continue

        linhas_filtradas.append(l)

    limpo = "\n".join(linhas_filtradas)
    limpo = re.sub(r"\s+([,.;:)])", r"\1", limpo)
    limpo = re.sub(r"[ \t]+", " ", limpo)
    limpo = re.sub(r"\n{2,}", "\n", limpo).strip()
    return limpo


def extrair_fracoes_artigo_paragrafo(texto_plano: str) -> list[dict[str, Any]]:
    """
    A partir de texto plano, aplica corte na fundamentação, limpa ruídos
    e extrai frações no nível artigo > parágrafo/caput.
    """
    texto_normativo = cortar_texto_ate_fundamentacao(texto_plano)
    limpo = limpar_ruido_legislativo(texto_normativo)

    if not limpo:
        return []

    padrao_art = re.compile(
        r"(?=(?:^|\n)\s*[“\"]?\s*art(?:igo)?\.\s*\d+[\wº°\-]*\.?)",
        flags=re.IGNORECASE | re.MULTILINE,
    )
    matches = list(padrao_art.finditer(limpo))

    if not matches:
        return [
            {
                "id_fracao": "item_1",
                "caminho": "texto > item_1",
                "artigo": "desconhecido",
                "item_alvo": limpo,
                "contexto_artigo": limpo,
                "chars_item": len(limpo),
            }
        ]

    fracoes: list[dict[str, Any]] = []
    contador = 1

    if matches[0].start() > 0:
        intro = limpo[: matches[0].start()].strip()
        if intro:
            fracoes.append(
                {
                    "id_fracao": f"frac_{contador:03d}",
                    "caminho": "emenda > cabeca_introducao",
                    "artigo": "introducao",
                    "item_alvo": intro,
                    "contexto_artigo": intro,
                    "chars_item": len(intro),
                }
            )
            contador += 1

    padrao_par = re.compile(
        r"(?=(?:^|\n)\s*(?:§\s*\d+º?|par[aá]grafo\s+[uú]nico)\b)",
        flags=re.IGNORECASE | re.MULTILINE,
    )

    for i, m in enumerate(matches):
        inicio = m.start()
        fim = matches[i + 1].start() if i + 1 < len(matches) else len(limpo)
        texto_artigo = limpo[inicio:fim].strip()

        m_ref = re.search(r"art(?:igo)?\.\s*\d+[\wº°\-]*\.?", texto_artigo, flags=re.IGNORECASE)
        art_label = m_ref.group(0).rstrip(".").lower() if m_ref else f"art_{i + 1}"

        partes_par = [p.strip() for p in padrao_par.split(texto_artigo) if p.strip()]

        for idx_p, parte in enumerate(partes_par):
            m_p = re.match(r"^(§\s*\d+º?|par[aá]grafo\s+[uú]nico)\b", parte, flags=re.IGNORECASE)
            if idx_p == 0 and not m_p:
                sub_label = "caput_e_incisos"
            elif m_p:
                sub_label = re.sub(r"\s+", " ", m_p.group(1)).strip().lower()
            else:
                sub_label = f"bloco_{idx_p + 1}"

            fracoes.append(
                {
                    "id_fracao": f"frac_{contador:03d}",
                    "caminho": f"{art_label} > {sub_label}",
                    "artigo": art_label,
                    "item_alvo": parte,
                    "contexto_artigo": texto_artigo,
                    "chars_item": len(parte),
                }
            )
            contador += 1

    return fracoes