"""Corta o texto do diário em blocos, um por extrato de contrato.

Partiu de https://github.com/robertfxbr/extrato-contratos (src/extrato/fatiar.py), que só lia
extratos iniciados por "Partes:". Aqui entram também os formatos da URBS e da COHAB, e o bloco
perde a assinatura do fim, que trazia a data de publicação e o nome do servidor.

A Fundação Cultural fica de fora de propósito: são contratos artísticos, quase todos com uma
pessoa só, e nenhum dos 475 vistos na Fase 0 tinha termo de obra.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

# Cabeçalho de página e títulos de seção, que caem no meio do extrato quando ele vira a página.
RUIDO = re.compile(
    r"DI[ÁA]RIO OFICIAL ELETR[ÔO]NICO.*?P[áa]gina \d+(?: de \d+)?"
    r"|(?:(?:Contratos|Conv[êe]nios) )?PROCURADORIA GERAL DO MUNIC[ÍI]PIO - PGM"
    r"|Torna p[úu]blico Extratos de Contratos,(?: Conv[êe]nios,)? Acordos e outros Ajustes\.?"
    r"|Torna p[úu]blico Extratos de Conv[êe]nios, Acordos e outros Ajustes\.?",
    re.IGNORECASE | re.DOTALL,
)

# "Companhia de Habitação Popular de Curitiba, 14 de dezembro de 2026": daqui em diante é
# assinatura, nunca dado do contrato.
ASSINATURA_DO_ATO = re.compile(
    r"(?:Procuradoria|Secretaria|Instituto|Funda[çc][ãa]o|C[âa]mara|Companhia|Ag[êe]ncia"
    r"|Pal[áa]cio Rio Branco|Pars|URBS|Curitiba S\.?A)"
    r"[^,.:]{0,90},\s*\d{1,2}º? de \w+ de \d{4}",
    re.IGNORECASE,
)
FIM_DO_ATO = re.compile(rf"AVISO DE PUBLICA[ÇC][ÃA]O|\bERRATA\b|{ASSINATURA_DO_ATO.pattern}", re.I)

# Partes: ... Objeto: ...   (a maioria dos órgãos)
# Em minúsculas, "pelas partes:" é o fim de uma ata de registro de preços, que não é contrato.
PARTES = re.compile(r"\b(?:Partes|PARTES)\s*:")
# Contratante: ... Contratada: ... Objeto: ...   (URBS e Pars)
CONTRATANTE = re.compile(r"\bContratante\s*:(?=.{5,250}?\bContratad[ao]\s*:)")
PROXIMO_EXTRATO = re.compile(r"\bEXTRATO\b", re.IGNORECASE)

# Na COHAB o objeto vem antes das partes, então o corte por "Partes:" separaria os dois.
ATO_DA_COHAB = re.compile(
    r"COHAB-?\s?CT(?:(?!AVISO DE PUBLICA).){0,700}?RESOLVE TORNAR p[úu]blico o"
    r"[^:]{0,120}?[.:](?P<extratos>.*?)"
    r"(?=Companhia de Habita[çc][ãa]o Popular de Curitiba, \d|AVISO DE PUBLICA|$)",
    re.IGNORECASE,
)
INICIO_COHAB = re.compile(r"\b(?:CONTRATO|OBJETO(?: DO CONTRATO)?)\s*:")

OBJETO = re.compile(r"\bObjeto\b", re.IGNORECASE)
TAMANHO_MINIMO = 80
TAMANHO_CABECALHO = 400


@dataclass(frozen=True)
class Bloco:
    texto: str
    # o que vem logo antes do extrato; alguns órgãos só põem número e processo ali
    cabecalho: str = ""

    @property
    def digest(self) -> str:
        """Identidade do bloco: o mesmo texto gera sempre o mesmo valor."""
        completo = f"{self.cabecalho}\n{self.texto}" if self.cabecalho else self.texto
        return hashlib.sha256(completo.encode("utf-8")).hexdigest()[:16]


def limpar(texto: str) -> str:
    """Tira cabeçalhos de página e junta tudo em uma linha."""
    em_linha = " ".join(texto.split())
    return " ".join(RUIDO.sub(" ", em_linha).split())


# onde termina a introdução do ato e começa o que identifica o contrato
FIM_DA_INTRODUCAO = re.compile(
    r".*(?:(?:abaixo|anexo|RESOLVE|Ajustes)\s*[:.]|AVISO DE PUBLICA[ÇC][ÃA]O N[º°]\s*\d+"
    # sem isto, o IPPUC herda o número do contrato publicado logo antes
    r"|IPPUC TORNA p[úu]blico o extrato de contrato,?)",
    re.IGNORECASE,
)
IDENTIFICA_CONTRATO = re.compile(
    r"(?:contrato|aditivo|termo|conv[êe]nio|processo|protocolo)[^\d]{0,60}\d", re.IGNORECASE
)


def _cabecalho(trecho: str) -> str:
    """Fica com o que vem depois da introdução, se aquilo tiver número de contrato ou processo."""
    trecho = FIM_DA_INTRODUCAO.sub("", trecho).strip()
    return trecho if IDENTIFICA_CONTRATO.search(trecho) else ""


def _tem_objeto(trecho: str) -> bool:
    """Ata de registro de preços lista "Item 1:", "Item 2:" e não é contrato."""
    objeto = OBJETO.search(trecho)
    return objeto is not None and not re.search(r"\bItem \d+\s*:", trecho[: objeto.start()])


def _fatiar_cohab(limpo: str) -> tuple[list[tuple[int, Bloco]], str]:
    """Devolve os blocos da COHAB e o texto com esses trechos apagados."""
    achados: list[tuple[int, Bloco]] = []
    restante = limpo
    for ato in ATO_DA_COHAB.finditer(limpo):
        extratos, deslocamento = ato["extratos"], ato.start("extratos")
        primeiro = INICIO_COHAB.search(extratos)
        if not primeiro or not PARTES.search(extratos):
            continue
        # o rótulo que abre o primeiro extrato do ato abre também os seguintes
        rotulo = re.escape(primeiro.group())
        inicios = [m.start() for m in re.finditer(rotulo, extratos)]
        for inicio, fim in zip(inicios, [*inicios[1:], len(extratos)], strict=True):
            achados.append((deslocamento + inicio, Bloco(extratos[inicio:fim].strip())))
        # espaços no lugar do trecho mantêm as posições do resto do texto
        fim_do_ato = ato.end("extratos")
        restante = (
            restante[:deslocamento] + " " * (fim_do_ato - deslocamento) + restante[fim_do_ato:]
        )
    return achados, restante


def fatiar(texto: str) -> list[Bloco]:
    limpo = limpar(texto)
    achados, restante = _fatiar_cohab(limpo)

    inicios = sorted(
        m.start() for padrao in (PARTES, CONTRATANTE) for m in padrao.finditer(restante)
    )
    fim_anterior = 0
    for posicao, inicio in enumerate(inicios):
        # o bloco acaba no que vier primeiro: outro extrato, a assinatura ou o fim do diário
        limite = inicios[posicao + 1] if posicao + 1 < len(inicios) else len(restante)
        for padrao in (PROXIMO_EXTRATO, FIM_DO_ATO):
            corte = padrao.search(restante, inicio + 1, limite)
            if corte:
                limite = corte.start()
        trecho = restante[inicio:limite].strip()

        # "partes:" também aparece em assinaturas e editais, que não têm objeto
        if len(trecho) >= TAMANHO_MINIMO and _tem_objeto(trecho):
            antes = restante[max(fim_anterior, inicio - TAMANHO_CABECALHO) : inicio]
            achados.append((inicio, Bloco(trecho, _cabecalho(antes))))
        fim_anterior = limite

    achados.sort(key=lambda achado: achado[0])
    return [bloco for _, bloco in achados if len(bloco.texto) >= TAMANHO_MINIMO]
