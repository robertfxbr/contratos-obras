"""Corta o texto do diário em blocos, um por extrato de contrato.

Copiado de https://github.com/robertfxbr/extrato-contratos (src/extrato/fatiar.py) com as mesmas
regras de corte, para o digest de um bloco ser igual nos dois projetos.

Limite conhecido: só reconhece extratos que começam com "Partes:". Os de URBS, COHAB, Câmara e
Fundação Cultural usam outros formatos. O tamanho da perda está em docs/fase-0.md.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

# Cabeçalho e rodapé repetidos em toda página do diário de Curitiba.
RUIDO = re.compile(
    r"DI[ÁA]RIO OFICIAL ELETR[ÔO]NICO.*?P[áa]gina \d+(?: de \d+)?",
    re.IGNORECASE | re.DOTALL,
)
INICIO = re.compile(r"Partes:", re.IGNORECASE)
FIM = re.compile(r"Partes:|EXTRATO\b", re.IGNORECASE)
TAMANHO_MINIMO = 80
TAMANHO_MAXIMO = 4000


@dataclass(frozen=True)
class Bloco:
    texto: str
    inicio: int  # posição no texto limpo, para saber o que ficou fora dos blocos
    fim: int
    truncado: bool = False  # passou de TAMANHO_MAXIMO e o fim ficou de fora

    @property
    def digest(self) -> str:
        """Identidade do bloco: o mesmo texto gera sempre o mesmo valor."""
        return hashlib.sha256(self.texto.encode("utf-8")).hexdigest()[:16]


def limpar(texto: str) -> str:
    """Tira o cabeçalho de página e junta tudo em uma linha."""
    return " ".join(RUIDO.sub(" ", texto).split())


def fatiar(texto: str) -> list[Bloco]:
    limpo = limpar(texto)
    blocos: list[Bloco] = []
    for marca in INICIO.finditer(limpo):
        # o bloco vai até o próximo extrato ou, se não houver, até o fim do diário
        proximo = FIM.search(limpo, marca.end())
        fim = proximo.start() if proximo else len(limpo)
        trecho = limpo[marca.start() : fim].strip()

        # "Partes:" também aparece em assinaturas, que são curtas ou não têm objeto
        if len(trecho) < TAMANHO_MINIMO or "Objeto" not in trecho:
            continue

        blocos.append(
            Bloco(
                texto=trecho[:TAMANHO_MAXIMO],
                inicio=marca.start(),
                fim=fim,
                truncado=len(trecho) > TAMANHO_MAXIMO,
            )
        )
    return blocos
