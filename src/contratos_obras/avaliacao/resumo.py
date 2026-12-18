"""Conta o que a extração tirou dos diários, sem dizer se está certo: isso é com o `avaliar`."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from contratos_obras.avaliacao.medir import CAMPOS
from contratos_obras.coleta.querido_diario import Diario
from contratos_obras.extracao.campos import Extrato, extrair
from contratos_obras.extracao.fatiar import fatiar
from contratos_obras.extracao.termos import tem_termo_de_obra


def resumir(diarios: list[Diario], pasta: Path) -> str:
    extratos: dict[str, Extrato] = {}
    for diario in diarios:
        texto = (pasta / diario.arquivo).read_text(encoding="utf-8", errors="replace")
        extratos |= {bloco.digest: extrair(bloco) for bloco in fatiar(texto)}

    todos = extratos.values()
    linhas = [
        "| Medida | Quantidade |",
        "|---|---|",
        f"| Diários | {len(diarios)} |",
        f"| Extratos únicos | {len(todos)} |",
        f"| Com termo de obra no objeto | {sum(tem_termo_de_obra(e.objeto) for e in todos)} |",
        f"| Valor é teto (Até R$) | {sum(e.valor_e_teto for e in todos)} |",
        f"| Parecem ser com pessoa física | {sum(e.pessoa_fisica for e in todos)} |",
    ]
    linhas += [f"| Tipo `{t}` | {n} |" for t, n in Counter(e.tipo for e in todos).most_common()]
    linhas += ["", "| Campo | Saiu vazio |", "|---|---|"]
    for campo in CAMPOS:
        vazios = sum(getattr(e, campo) is None for e in todos)
        linhas.append(f"| `{campo}` | {vazios} |")
    return "\n".join(linhas)
