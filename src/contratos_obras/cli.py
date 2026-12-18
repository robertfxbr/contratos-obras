"""Comandos do projeto: python -m contratos_obras <comando>."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from contratos_obras.avaliacao.conferencia import pagina, salvar_casos, sortear
from contratos_obras.avaliacao.medir import ler_casos, medir, relatorio
from contratos_obras.avaliacao.resumo import resumir
from contratos_obras.coleta import querido_diario as qd

DADOS = Path("dados")
GABARITO = Path("avaliacao/gabarito.jsonl")
AMOSTRA = Path("avaliacao/amostra.jsonl")
RELATORIO = Path("avaliacao/relatorio.md")
PAGINA = Path("avaliacao/conferencia.html")


def coletar(opcoes: argparse.Namespace) -> int:
    try:
        diarios = qd.listar(opcoes.desde, opcoes.ate)
    except OSError as erro:
        print(f"a API do Querido Diário não respondeu: {erro}", file=sys.stderr)
        return 1
    qd.salvar_lista(diarios, opcoes.dados / "diarios.json")
    falhas = qd.coletar(diarios, opcoes.dados / "textos")
    for diario, motivo in falhas.items():
        print(f"falhou: {diario.data} {motivo}", file=sys.stderr)
    print(f"{len(diarios)} diários no período, {len(diarios) - len(falhas)} no disco")
    return 1 if falhas else 0


def avaliar(opcoes: argparse.Namespace) -> int:
    casos = ler_casos(GABARITO)
    placar = medir(casos)
    texto = relatorio(casos)
    if opcoes.escrever:
        RELATORIO.write_text(texto, encoding="utf-8", newline="\n")
    print(texto)
    if placar.taxa_geral < opcoes.minimo:
        print(f"acerto abaixo do mínimo de {opcoes.minimo:.0%}", file=sys.stderr)
        return 1
    return 0


def resumo(opcoes: argparse.Namespace) -> int:
    print(resumir(qd.ler_lista(opcoes.dados / "diarios.json"), opcoes.dados / "textos"))
    return 0


def amostrar(opcoes: argparse.Namespace) -> int:
    diarios = [
        d
        for d in qd.ler_lista(opcoes.dados / "diarios.json")
        if opcoes.desde <= d.data <= opcoes.ate and d.data not in opcoes.fora
    ]
    casos = sortear(
        diarios,
        opcoes.dados / "textos",
        quantidade=opcoes.quantidade,
        de_obra=opcoes.de_obra,
        semente=opcoes.semente,
    )
    salvar_casos(casos, AMOSTRA)
    print(f"{len(casos)} casos de {len(diarios)} diários em {AMOSTRA}")
    return 0


def conferencia(opcoes: argparse.Namespace) -> int:
    casos = ler_casos(GABARITO)
    ja_no_gabarito = {caso.id for caso in casos}
    casos += [caso for caso in ler_casos(AMOSTRA) if caso.id not in ja_no_gabarito]
    PAGINA.write_text(pagina(casos), encoding="utf-8")
    print(f"{len(casos)} casos para conferir em {PAGINA}")
    return 0


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="contratos_obras")
    parser.add_argument("--dados", type=Path, default=DADOS, help="pasta dos arquivos baixados")
    comandos = parser.add_subparsers(required=True)

    p = comandos.add_parser("coletar", help="baixa os diários do período")
    p.add_argument("--desde", required=True, metavar="AAAA-MM-DD")
    p.add_argument("--ate", required=True, metavar="AAAA-MM-DD")
    p.set_defaults(executar=coletar)

    p = comandos.add_parser("resumo", help="conta o que foi extraído dos diários coletados")
    p.set_defaults(executar=resumo)

    p = comandos.add_parser("avaliar", help="mede a extração contra o gabarito")
    p.add_argument("--escrever", action="store_true", help=f"atualiza {RELATORIO.as_posix()}")
    p.add_argument(
        "--minimo", type=float, default=0.0, help="reprova abaixo deste acerto, de 0 a 1"
    )
    p.set_defaults(executar=avaliar)

    p = comandos.add_parser("amostrar", help="sorteia blocos para conferir à mão")
    p.add_argument("--desde", required=True, metavar="AAAA-MM-DD")
    p.add_argument("--ate", required=True, metavar="AAAA-MM-DD")
    p.add_argument("--fora", nargs="*", default=[], metavar="AAAA-MM-DD", help="dias a pular")
    p.add_argument("--quantidade", type=int, default=30)
    p.add_argument("--de-obra", type=int, default=10, help="quantos com termo de obra")
    p.add_argument("--semente", type=int, default=2026)
    p.set_defaults(executar=amostrar)

    p = comandos.add_parser("conferencia", help="gera a página de conferência")
    p.set_defaults(executar=conferencia)

    opcoes = parser.parse_args(argumentos)
    return opcoes.executar(opcoes)
