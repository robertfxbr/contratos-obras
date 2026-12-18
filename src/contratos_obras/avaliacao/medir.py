"""Compara o que a extração devolve com o gabarito conferido à mão."""

from __future__ import annotations

import json
import unicodedata
from collections import Counter
from dataclasses import asdict, dataclass, field, fields
from datetime import date
from decimal import Decimal
from pathlib import Path

from contratos_obras.extracao.campos import Extrato, extrair
from contratos_obras.extracao.fatiar import Bloco

CAMPOS = tuple(f.name for f in fields(Extrato))
ACERTO, ERROU, FALTOU, INVENTOU = "acerto", "errou", "faltou", "inventou"
TITULOS = {
    "conferencia": "Casos novos, que não orientaram as regras",
    "desenvolvimento": "Casos que orientaram as regras",
}


@dataclass(frozen=True)
class Caso:
    id: str
    fonte: str
    texto: str
    cabecalho: str
    esperado: dict  # campo que ainda não foi conferido fica de fora do dicionário
    origem: str = "conferencia"


@dataclass
class Placar:
    casos: int = 0
    contagem: dict[str, Counter] = field(default_factory=lambda: {c: Counter() for c in CAMPOS})
    erros: list[tuple[str, str, str, object, object]] = field(default_factory=list)

    def taxa(self, campo: str) -> float | None:
        total = self.contagem[campo].total()
        return self.contagem[campo][ACERTO] / total if total else None

    @property
    def taxa_geral(self) -> float:
        total = sum(c.total() for c in self.contagem.values())
        return sum(c[ACERTO] for c in self.contagem.values()) / total if total else 0.0


def como_json(extrato: Extrato) -> dict:
    """Datas e valores viram texto, para caber em JSON sem perder centavo."""
    return {
        campo: str(valor) if isinstance(valor, date | Decimal) else valor
        for campo, valor in asdict(extrato).items()
    }


def _normalizar(valor: object) -> object:
    """Maiúscula, acento, espaço e pontuação na ponta não contam como erro."""
    if not isinstance(valor, str):
        return valor
    sem_acento = unicodedata.normalize("NFKD", valor).encode("ascii", "ignore").decode("ascii")
    return " ".join(sem_acento.upper().split()).strip(" .,;-") or None


def comparar(esperado: object, obtido: object) -> str:
    """Separa três erros diferentes. "inventou" é o mais grave: o diário não dizia nada."""
    esperado, obtido = _normalizar(esperado), _normalizar(obtido)
    if esperado == obtido:
        return ACERTO
    if esperado is None:
        return INVENTOU
    return FALTOU if obtido is None else ERROU


def ler_casos(caminho: Path) -> list[Caso]:
    linhas = caminho.read_text(encoding="utf-8").splitlines()
    return [Caso(**json.loads(linha)) for linha in linhas if linha.strip()]


def medir(casos: list[Caso]) -> Placar:
    placar = Placar(casos=len(casos))
    for caso in casos:
        obtido = como_json(extrair(Bloco(caso.texto, caso.cabecalho)))
        for campo, esperado in caso.esperado.items():
            resultado = comparar(esperado, obtido[campo])
            placar.contagem[campo][resultado] += 1
            if resultado != ACERTO:
                placar.erros.append((caso.id, campo, resultado, esperado, obtido[campo]))
    return placar


def _celula(valor: object) -> str:
    """Texto longo é cortado, e a barra vertical quebraria a tabela."""
    if valor is None:
        return "(vazio)"
    texto = str(valor).replace("|", "/")
    return texto if len(texto) <= 120 else f"{texto[:117]}..."


def _tabela(placar: Placar) -> list[str]:
    linhas = [
        "| Campo | Acerto | Acertos / conferidos | Errou | Faltou | Inventou |",
        "|---|---|---|---|---|---|",
    ]
    for campo in CAMPOS:
        c, taxa = placar.contagem[campo], placar.taxa(campo)
        acerto = "ainda não conferido" if taxa is None else f"{taxa:.1%}"
        linhas.append(
            f"| `{campo}` | {acerto} | {c[ACERTO]}/{c.total()} "
            f"| {c[ERROU]} | {c[FALTOU]} | {c[INVENTOU]} |"
        )
    return linhas


def relatorio(casos: list[Caso]) -> str:
    """Uma tabela por origem: só os casos de conferência medem o que a regra faz em texto novo."""
    linhas = [
        "# Avaliação da extração",
        "",
        "Gerado por `python -m contratos_obras avaliar --escrever`. Não edite à mão.",
        "",
        "**Errou**: extraiu um valor diferente. **Faltou**: estava no texto e saiu vazio. "
        "**Inventou**: o texto não trazia e saiu preenchido.",
    ]
    for origem, titulo in TITULOS.items():
        placar = medir([caso for caso in casos if caso.origem == origem])
        if not placar.casos:
            continue
        linhas += [
            "",
            f"## {titulo}",
            "",
            f"{placar.casos} casos, **{placar.taxa_geral:.1%}** de acerto somando os campos.",
            "",
            *_tabela(placar),
            "",
        ]
        if placar.erros:
            linhas += ["| Caso | Campo | Tipo | Esperado | Obtido |", "|---|---|---|---|---|"]
            linhas += [
                f"| `{caso}` | `{campo}` | {tipo} | {_celula(esperado)} | {_celula(obtido)} |"
                for caso, campo, tipo, esperado, obtido in placar.erros
            ]
        else:
            linhas.append("Nenhum erro nos campos conferidos.")
    return "\n".join(linhas) + "\n"
