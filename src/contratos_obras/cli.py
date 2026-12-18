"""Comandos do projeto: python -m contratos_obras <comando>."""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

import uvicorn
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from contratos_obras.avaliacao.conferencia import pagina, salvar_casos, sortear
from contratos_obras.avaliacao.medir import ler_casos, medir, relatorio
from contratos_obras.avaliacao.resumo import resumir
from contratos_obras.banco import carga
from contratos_obras.banco.busca import buscar as consulta_de_busca
from contratos_obras.banco.conexao import criar_motor, migrar
from contratos_obras.classificacao import conferir, rotulos
from contratos_obras.classificacao.gravar import classificar_contratos
from contratos_obras.classificacao.medir import PALAVRAS
from contratos_obras.classificacao.medir import medir as medir_classificadores
from contratos_obras.classificacao.medir import relatorio as relatorio_da_classificacao
from contratos_obras.coleta import querido_diario as qd

DADOS = Path("dados")
GABARITO = Path("avaliacao/gabarito.jsonl")
AMOSTRA = Path("avaliacao/amostra.jsonl")
RELATORIO = Path("avaliacao/relatorio.md")
PAGINA = Path("avaliacao/conferencia.html")
AMOSTRA_DE_ROTULOS = Path("avaliacao/rotulos_amostra.jsonl")
ROTULOS = Path("avaliacao/rotulos.csv")
PAGINA_DE_ROTULOS = Path("avaliacao/conferencia_rotulos.html")
ROTULOS_CONFERIDOS = Path("avaliacao/rotulos_conferidos.jsonl")
RELATORIO_DA_CLASSIFICACAO = Path("avaliacao/classificacao.md")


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


def carregar(opcoes: argparse.Namespace) -> int:
    lista = opcoes.dados / "diarios.json"
    if not lista.exists():
        print(f"{lista} não existe: rode antes o comando coletar", file=sys.stderr)
        return 1
    motor = criar_motor()
    migrar(motor)
    # uma transação só: se algo falhar no meio, o banco fica como estava
    with Session(motor) as sessao, sessao.begin():
        if opcoes.refazer:
            carga.esvaziar(sessao)
        resultado = carga.carregar(sessao, qd.ler_lista(lista), opcoes.dados / "textos")
        print("| Tabela | Inseridos agora | Total |\n|---|---|---|")
        for tabela in carga.TABELAS:
            nome = tabela.__tablename__
            total = sessao.scalar(select(func.count()).select_from(tabela))
            print(f"| {nome} | {resultado.inseridos[nome]} | {total} |")
        ligados = sessao.scalar(select(func.count(carga.Aditivo.contrato_id)))
    print(f"\naditivos ligados a um contrato da base: {ligados}")
    print(f"ligações alteradas agora: {resultado.ligacoes_alteradas}")
    print(f"extratos com pessoa física, deixados de fora: {resultado.pessoa_fisica}")
    for data in resultado.sem_texto:
        print(f"sem o texto do diário de {data}: rode o comando coletar", file=sys.stderr)
    return 1 if resultado.sem_texto else 0


def buscar(opcoes: argparse.Namespace) -> int:
    consulta = consulta_de_busca(opcoes.termo)
    with Session(criar_motor()) as sessao:
        total = sessao.scalar(select(func.count()).select_from(consulta.subquery()))
        print(f"{total} contratos com {opcoes.termo!r}")
        for contrato in sessao.scalars(consulta.limit(opcoes.limite)):
            print(f"{contrato.diario.data} | {contrato.numero} | {contrato.objeto[:110]}")
    return 0


def sortear_rotulos(opcoes: argparse.Namespace) -> int:
    if ROTULOS.exists():  # pode ter horas de trabalho de alguém
        print(f"{ROTULOS} já existe; apague antes se quiser sortear de novo", file=sys.stderr)
        return 1
    consulta = (
        select(carga.Contrato.digest, carga.Diario.data, carga.Contrato.objeto)
        .join(carga.Contrato.diario)
        .where(carga.Contrato.objeto.is_not(None))
    )
    with Session(criar_motor()) as sessao:
        candidatos = [
            rotulos.Candidato(digest, data.isoformat(), objeto)
            for digest, data, objeto in sessao.execute(consulta)
        ]
    sorteados = rotulos.sortear(
        candidatos, vizinhanca=opcoes.vizinhanca, resto=opcoes.resto, semente=opcoes.semente
    )
    rotulos.salvar(sorteados, AMOSTRA_DE_ROTULOS, ROTULOS)
    print(f"{len(sorteados)} de {len(candidatos)} contratos em {ROTULOS}")
    for faixa, quantos in Counter(s.faixa for s in sorteados).items():
        print(f"{faixa}: {quantos}")
    return 0


def conferir_rotulos(opcoes: argparse.Namespace) -> int:
    amostra = rotulos.ler_amostra(AMOSTRA_DE_ROTULOS)
    respostas = rotulos.ler_respostas(ROTULOS, amostra)
    print(rotulos.andamento(amostra, respostas))
    return 1 if respostas.problemas else 0


def _rotulos_completos() -> tuple[list[rotulos.Sorteado], dict[int, str]]:
    amostra = rotulos.ler_amostra(AMOSTRA_DE_ROTULOS)
    respostas = rotulos.ler_respostas(ROTULOS, amostra)
    if respostas.problemas or len(respostas.categorias) < len(amostra):
        raise SystemExit("rótulos incompletos ou com erro; rode conferir-rotulos")
    return amostra, respostas.categorias


def pagina_de_rotulos(opcoes: argparse.Namespace) -> int:
    amostra, _ = _rotulos_completos()
    PAGINA_DE_ROTULOS.write_text(conferir.pagina(amostra, ROTULOS), encoding="utf-8")
    print(f"{len(amostra)} casos para conferir em {PAGINA_DE_ROTULOS}")
    return 0


def aplicar_conferencia(opcoes: argparse.Namespace) -> int:
    conferidos = conferir.aplicar(opcoes.respostas, ROTULOS, ROTULOS_CONFERIDOS)
    print("\n".join(conferir.resumo(conferidos, len(rotulos.ler_amostra(AMOSTRA_DE_ROTULOS)))))
    return 0


def medir_classificador(opcoes: argparse.Namespace) -> int:
    amostra, categorias = _rotulos_completos()
    medicao = medir_classificadores(amostra, categorias)
    conferidos = conferir.ler_conferidos(ROTULOS_CONFERIDOS)
    texto = relatorio_da_classificacao(medicao, conferir.resumo(conferidos, len(amostra)))
    if opcoes.escrever:
        RELATORIO_DA_CLASSIFICACAO.write_text(texto, encoding="utf-8", newline="\n")
    print(texto)
    if medicao.f1(PALAVRAS) < opcoes.minimo:
        print(f"F1 macro abaixo do mínimo de {opcoes.minimo}", file=sys.stderr)
        return 1
    return 0


def classificar(opcoes: argparse.Namespace) -> int:
    amostra, categorias = _rotulos_completos()
    with Session(criar_motor()) as sessao, sessao.begin():
        classificar_contratos(sessao, {s.objeto: categorias[s.n] for s in amostra})
        sessao.flush()
        contagem = select(carga.Contrato.categoria, func.count()).group_by(carga.Contrato.categoria)
        por_categoria = {categoria: quantos for categoria, quantos in sessao.execute(contagem)}
    print("| Categoria | Contratos |\n|---|---|")
    for categoria in rotulos.CATEGORIAS:
        print(f"| `{categoria}` | {por_categoria.get(categoria, 0)} |")
    return 0


def servir(opcoes: argparse.Namespace) -> int:
    uvicorn.run("contratos_obras.api.app:criar_app", factory=True, port=opcoes.porta)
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

    p = comandos.add_parser("carregar", help="cria as tabelas e leva os diários para o banco")
    p.add_argument(
        "--refazer",
        action="store_true",
        help="esvazia as tabelas antes, para quando a regra de extração mudar",
    )
    p.set_defaults(executar=carregar)

    p = comandos.add_parser("buscar", help="procura no objeto dos contratos")
    p.add_argument("termo")
    p.add_argument("--limite", type=int, default=10)
    p.set_defaults(executar=buscar)

    p = comandos.add_parser("sortear-rotulos", help="cria a planilha de objetos para rotular")
    p.add_argument("--vizinhanca", type=int, default=90, help="quantos parecidos com obra")
    p.add_argument("--resto", type=int, default=60, help="quantos do restante da base")
    p.add_argument("--semente", type=int, default=2026)
    p.set_defaults(executar=sortear_rotulos)

    p = comandos.add_parser("conferir-rotulos", help="mostra quanto falta e o que está errado")
    p.set_defaults(executar=conferir_rotulos)

    p = comandos.add_parser("pagina-de-rotulos", help="gera a página de conferência dos rótulos")
    p.set_defaults(executar=pagina_de_rotulos)

    p = comandos.add_parser("aplicar-conferencia", help="leva as respostas da página à planilha")
    p.add_argument("respostas", type=Path, help="o arquivo baixado da página")
    p.set_defaults(executar=aplicar_conferencia)

    p = comandos.add_parser("medir-classificador", help="compara os classificadores")
    p.add_argument("--escrever", action="store_true", help=f"grava {RELATORIO_DA_CLASSIFICACAO}")
    p.add_argument("--minimo", type=float, default=0.0, help="falha se o F1 macro for menor")
    p.set_defaults(executar=medir_classificador)

    p = comandos.add_parser("classificar", help="grava a categoria dos contratos no banco")
    p.set_defaults(executar=classificar)

    p = comandos.add_parser("servir", help="sobe a API nesta máquina")
    p.add_argument("--porta", type=int, default=8000)
    p.set_defaults(executar=servir)

    opcoes = parser.parse_args(argumentos)
    try:
        return opcoes.executar(opcoes)
    except OperationalError as erro:
        print(f"o banco não respondeu: {erro.orig}", file=sys.stderr)
        print("para subir o banco local: docker compose up -d --wait", file=sys.stderr)
        return 1
