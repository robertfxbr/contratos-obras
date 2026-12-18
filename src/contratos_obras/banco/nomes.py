"""Deixa comparáveis os nomes e números que o diário escreve de vários jeitos."""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher


def chave(texto: str) -> str:
    """ "Fundação  Acme S/A." vira "FUNDACAO ACME S A"."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^A-Z0-9]+", " ", sem_acento.upper()).split())


# O diário tem 171 grafias para estes órgãos, quase todas com a secretaria junto do município.
# Quem assina o contrato é o município, e é a numeração dele que vale: daí um órgão só.
ORGAOS = {
    "MUNICIPIO DE CURITIBA": "Município de Curitiba",
    "FUNDACAO ESTATAL DE ATENCAO A SAUDE": "Fundação Estatal de Atenção à Saúde (FEAS)",
    "FUNDACAO DE ACAO SOCIAL": "Fundação de Ação Social (FAS)",
    "URBS": "URBS - Urbanização de Curitiba S.A.",
    "CAMARA MUNICIPAL DE CURITIBA": "Câmara Municipal de Curitiba",
    "INSTITUTO MUNICIPAL DE TURISMO": "Instituto Municipal de Turismo",
    "COMPANHIA DE HABITACAO": "Companhia de Habitação Popular de Curitiba (COHAB)",
    "INSTITUTO MUNICIPAL DE ADMINISTRACAO PUBLICA": (
        "Instituto Municipal de Administração Pública (IMAP)"
    ),
    "INSTITUTO CURITIBA DE SAU": "Instituto Curitiba de Saúde (ICS)",  # há "SAÚIDE" no diário
    "INSTITUTO DE PESQUISA E PLANEJAMENTO URBANO DE CURITIBA": (
        "Instituto de Pesquisa e Planejamento Urbano de Curitiba (IPPUC)"
    ),
    "INSTITUTO DE PREVIDENCIA DOS SERVIDORES DO MUNICIPIO DE CURITIBA": (
        "Instituto de Previdência dos Servidores do Município de Curitiba (IPMC)"
    ),
    "COMPANHIA DE DESENVOLVIMENTO DE CURITIBA": "Curitiba S.A.",
    "PARS S A": "Pars S.A.",
}


def nome_do_orgao(publicado: str) -> str:
    """Nome único do órgão. Um que não esteja na lista entra como foi publicado."""
    procurado = chave(publicado)
    for comeco, nome in ORGAOS.items():
        if procurado.startswith(comeco):
            return nome
    return publicado


def chave_do_numero(numero: str) -> str:
    """ "1.182/2024" e "01182/2024" são o mesmo contrato."""
    partes = re.split(r"[/-]", numero.replace(".", ""))
    return "/".join(parte.lstrip("0") or "0" for parte in partes)


FORMA_JURIDICA = re.compile(r"\b(?:LTDA|EIRELI|S A|S S|ME|EPP|MEI)\b")
SEMELHANCA_MINIMA = 0.85


def mesma_empresa(um: str, outro: str) -> bool:
    """Aceita erro de digitação, quebra de linha e nome mais comprido.

    Só serve para confirmar uma ligação que o órgão e o número já indicaram. Sozinha, juntaria
    empresas de nomes parecidos.
    """
    a, b = (FORMA_JURIDICA.sub("", chave(nome)).replace(" ", "") for nome in (um, outro))
    if not a or not b:
        return False
    return (
        a.startswith(b)
        or b.startswith(a)
        or SequenceMatcher(None, a, b).ratio() >= (SEMELHANCA_MINIMA)
    )


CPF = re.compile(r"\d{3}\.\d{3}\.\d{3}\s*-\s*\d{2}\b|(?<=CPF )\d{11}\b")


def sem_cpf(texto: str) -> str:
    """O diário publica CPF de algumas pessoas. O banco não precisa dele."""
    return CPF.sub("[CPF omitido]", texto)
