"""Separa quem contrata de quem é contratado.

O diário não põe rótulo em cada parte. A saída é reconhecer os órgãos, que são poucos e
conhecidos: o que sobra depois do nome do órgão é a contratada.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from contratos_obras.extracao.cnpj import normalizar_cnpj


@dataclass(frozen=True)
class Partes:
    orgao: str | None
    contratada: str | None
    cnpj: str | None
    pessoa_fisica: bool


TRACO = r"\s?[-–]\s?"
ORGAOS = re.compile(
    "|".join(
        (
            # "MUNICÍPIO DE CURITIBA através da SECRETARIA ... ." vai até o ponto
            r"Munic[íi]pio de Curitiba"
            r"(?:,? (?:atrav[ée]s|por (?:meio|interm[ée]dio))(?: d[aeo]s?)? [^.]+)?",
            rf"Instituto Municipal de Turismo(?:{TRACO}Curitiba Turismo)?",
            rf"Instituto de Pesquisa e Planejamento Urbano de Curitiba(?:{TRACO}IPPUC)?",
            rf"Instituto Municipal de Administra[çc][ãa]o P[úu]blica(?:{TRACO}IMAP)?",
            rf"Instituto Curitiba de Sa[úu]i?de(?:{TRACO}ICS)?",
            r"Instituto de Previd[êe]ncia dos Servidores do Munic[íi]pio de Curitiba"
            rf"(?:{TRACO}IPMC)?",
            rf"Funda[çc][ãa]o de A[çc][ãa]o Social(?:{TRACO}FAS)?",
            rf"Funda[çc][ãa]o Estatal de Aten[çc][ãa]o [àa] Sa[úu]de(?:{TRACO}FEAS)?",
            r"C[âa]mara Municipal de Curitiba",
            rf"Companhia de Habita[çc][ãa]o(?: Popular)? de Curitiba(?:{TRACO}COHAB{TRACO}CT)?",
            rf"Companhia de Desenvolvimento de Curitiba(?:{TRACO}Curitiba S\.?A\.?)?",
            rf"URBS(?:{TRACO}Urbaniza[çc][ãa]o de Curitiba S\.?/?A\.?)?",
            r"Pars S\.?/?A\.?",
        )
    ),
    re.IGNORECASE,
)

# o que pode haver entre o nome do órgão e o da contratada
LIGACAO = re.compile(
    r"^[\s.,;]*(?:[-–,]?\s*(?:inscrit[ao] no )?CNPJ[^\d]{0,12}[\d./\s-]+)?[\s.,;–-]*"
    r"(?:(?:e|com)\s+)?(?:de outro lado,?\s+)?(?:(?:a|o)\s+)?(?:empresa\s*:?\s+)?",
    re.IGNORECASE,
)
# onde o nome da contratada acaba
FIM_DO_NOME = re.compile(
    r"\s*[-–,(]?\s*\b(?:CNPJ|CPF|inscrit[ao]|doravante)\b.*$|\s+Item \d+\s*:.*$",
    re.IGNORECASE | re.DOTALL,
)

# quando o diário muda de coluna, o título do ato vizinho cai dentro do nome
TITULO_DO_VIZINHO = re.compile(
    rf"(?:\.\s+|(?<=LTDA) )(?:{ORGAOS.pattern}).*$"
    r"|\.?\s+(?:Torna p[úu]bl|PRAZOS\b|VALOR TOTAL\b).*$",
    re.IGNORECASE | re.DOTALL,
)

# "ORGANIZAÇÃO DA SOCIEDADE CIVIL – NOME": o rótulo separa as secretarias da entidade
ROTULO_OSC = re.compile(
    r"^.*Organiza[çc][ãa]o da Sociedade Civil(?:\s*[-–]?\s*OSC)?\s*[-–,:.]?\s*",
    re.IGNORECASE | re.DOTALL,
)

# palavra que não aparece em nome de gente
DE_EMPRESA = re.compile(
    # forma jurídica; "LTDA" pode vir colado na palavra anterior
    r"LTDA\b|\b(?:S\.?\s?/?A|EIRELI|ME|MEI|EPP|SPE|S/S|CIA|COMPANHIA|CONS[ÓO]RCIO|COOPERATIVA)\b"
    # entidade
    r"|\b(?:ASSOCIA|INSTITUT|INTITUT|FUNDA[ÇC]|CENTRO|CASA|LAR|GRUPO|PROJETO|SOCIEDADE|FEDERA"
    r"|CONFEDERA|LIGA|UNI[ÃA]O|UNIVERSIDADE|FACULDADE|ESCOLA|COL[ÉE]GIO|HOSPITA|CL[ÍI]NICA|IGREJA"
    r"|PAR[ÓO]QUIA|CONSELHO|CLUBE|ACADEMIA|A[ÇC][ÃA]O|APAE|MITRA|PEQUENO|ORGANIZA|MOVIMENTO"
    r"|N[ÚU]CLEO|REDE|COLETIVO|ORDEM|ONG|CRUZ|BENEFICENTE|PROMO[ÇC]|ASSIST[ÊE]NCIA|SOCORRO|SESC|SENA[CI]"
    r"|SESI|ESTADO|MUNIC[ÍI]PIO|MINIST[ÉE]RIO|SECRETARIA|AG[ÊE]NCIA|BINACIONAL|BRASIL|PARAN[ÁA]\b"
    # ramo de atividade
    r"|EMPRESA|SERVI|COM[ÉE]RCI|MERCEARIA|IND[ÚU]STRI|ENGENHARIA|CONSTRU|PRODU[ÇC]|EVENTOS"
    r"|CONSULTORIA|TREINAMENTO|GEST[ÃA]O|BANCO|CAIXA|LICITA|PRESTA|LOCA[ÇC]|IMOBILI|EMPREENDIMENTO"
    r"|SISTEMA|TECNOLOGIA|TRANSPORTE|T[ÉE]CNICA|REFRIGERA|DISTRIBUI|EQUIPAMENTO)",
    re.IGNORECASE,
)


def parece_pessoa_fisica(nome: str, cnpj: str | None) -> bool:
    """Uma ou mais pessoas: só palavras, sem CNPJ e sem nada que lembre empresa.

    É uma suposição, e por isso só serve para deixar o registro de fora, nunca para publicar.
    """
    if cnpj or DE_EMPRESA.search(nome):
        return False
    if len(nome.split()) < 2:
        return False
    pessoas = re.split(r"\s*,\s*|\s+e\s+", nome, flags=re.IGNORECASE)
    return all(re.fullmatch(r"(?:[^\W\d_]+\.?\s*){1,7}", pessoa) for pessoa in pessoas)


def _trecho_das_partes(texto: str) -> str:
    """Do rótulo até o próximo campo. Cada formato tem o seu."""
    contratada = re.search(r"\bContratad[ao]\s*:\s*(.*?)\s*\bObjeto\s*:", texto, re.IGNORECASE)
    contratante = re.match(r"Contratante\s*:\s*(.*?)\s*\bContratad[ao]\s*:", texto, re.IGNORECASE)
    if contratante and contratada:
        return f"{contratante[1]}\n{contratada[1]}"
    partes = re.search(
        r"\bPartes\s*:\s*(.*?)\s*(?:\b(?:Objeto|Assinatura|Prazos?|Valor(?: \w+)?|Contrato|Motivo"
        r"|Processo|Vig[êe]ncia)\s*:|$)",
        texto,
        re.IGNORECASE,
    )
    return partes[1] if partes else ""


def separar_partes(texto: str) -> Partes:
    trecho = _trecho_das_partes(texto)
    if "\n" in trecho:  # URBS: cada parte tem rótulo, não é preciso adivinhar onde uma acaba
        nome_do_orgao, resto = trecho.split("\n", 1)
        achado = ORGAOS.match(nome_do_orgao)
        orgao = achado.group() if achado else nome_do_orgao
    else:
        achado = ORGAOS.match(trecho)
        if not achado:
            return Partes(None, None, None, False)
        orgao, resto = achado.group(), trecho[achado.end() :]
        # "Município, a COHAB, como gestora do fundo, e a empresa X": vale o que vem por último
        varios = re.split(r"\be a empresa\b", resto, flags=re.IGNORECASE)
        if len(varios) > 1:
            resto = varios[-1]

    resto = LIGACAO.sub("", ROTULO_OSC.sub("", resto), count=1)
    # "Município de Curitiba e a COHAB-CT. Construtora X": os dois órgãos contratam
    outro_orgao = ORGAOS.match(resto)
    if outro_orgao and re.match(r"\s*\.\s*\w", resto[outro_orgao.end() :]):
        resto = resto[outro_orgao.end() :]
        orgao = trecho.removesuffix(resto)
        resto = LIGACAO.sub("", resto, count=1)
    cnpj = normalizar_cnpj(resto)
    nome = TITULO_DO_VIZINHO.sub("", FIM_DO_NOME.sub("", resto)).strip(" .,;–-") or None
    return Partes(
        orgao=orgao.strip(" .,;–-"),
        contratada=nome,
        cnpj=cnpj,
        pessoa_fisica=bool(nome) and parece_pessoa_fisica(nome, cnpj),
    )
