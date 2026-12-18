"""Sorteia os objetos que uma pessoa vai rotular e lê o que ela respondeu."""

from __future__ import annotations

import csv
import json
import random
import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

from contratos_obras.classificacao.parecidos import agrupar, sem_numeros
from contratos_obras.extracao.termos import tem_termo_de_obra

CATEGORIAS = (
    "obra_nova",
    "reforma_manutencao",
    "infraestrutura_viaria",
    "projeto_engenharia",
    "nao_obra",
)

# Palavras de vizinhança: pegam obra que não se chama obra, como "implantação da cancha", e
# também o que se parece com obra sem ser. Os dois servem para o classificador aprender a divisa.
VIZINHANCA = re.compile(
    r"paviment|asf[áa]lt|betumin|CBUQ|vi[áa]ria|drenagem|trincheira|gabi[ãa]o|cal[çc]ad|predia|pr[ée]dio|pintura|impermeabiliza|telhad|cobertura|forro"
    r"|calha|divis[óo]ria|\bpisos?\b|alambrad|serralheria|demoli|terrapl|geot[ée]c|topogr|sondage"
    r"|laudo|arquitet|empreitada|implanta[çc][ãa]o d|sinaliza[çc][ãa]o|ilumina[çc][ãa]o|semaf|ponte"
    r"|viaduto|passarela|ciclovia|\bmuros?\b|galeria|cancha|quadra|parquinho|playground|elevador"
    r"|climatiza|ar.condicionado|jardinagem|ro[çc]ada|arboriza|paisagis|entulho|eco ?ponto"
    r"|el[ée]tric[ao]|hidr[áa]ulic",
    re.IGNORECASE,
)
POR_GRUPO = 3  # de objetos quase iguais, três bastam


@dataclass(frozen=True)
class Candidato:
    digest: str
    data: str
    objeto: str


@dataclass(frozen=True)
class Sorteado:
    n: int
    digest: str
    data: str
    objeto: str
    grupo: int
    faixa: str  # termo_de_obra, vizinhanca ou resto
    peso: float  # quantos contratos da base este representa


def faixa_de(objeto: str) -> str:
    if tem_termo_de_obra(objeto):
        return "termo_de_obra"
    return "vizinhanca" if VIZINHANCA.search(objeto) else "resto"


def sortear(
    candidatos: list[Candidato], *, vizinhanca: int, resto: int, semente: int
) -> list[Sorteado]:
    """Leva até três de cada grupo com termo de obra e sorteia nas outras duas faixas.

    A amostra fica com muito mais obra que a base. O peso desfaz isso na hora de medir. Objetos
    que só diferem em números entram uma vez e contam pelos repetidos.
    """
    sorteio = random.Random(semente)
    repetidos: dict[str, list[Candidato]] = defaultdict(list)
    for candidato in sorted(candidatos, key=lambda c: c.digest):  # a ordem do banco não influi
        repetidos[sem_numeros(candidato.objeto)].append(candidato)
    candidatos = [iguais[0] for iguais in repetidos.values()]
    vezes = [len(iguais) for iguais in repetidos.values()]
    grupos = agrupar([c.objeto for c in candidatos])

    faixas: dict[str, list[int]] = defaultdict(list)
    for i, candidato in enumerate(candidatos):
        faixas[faixa_de(candidato.objeto)].append(i)

    pesos: dict[int, float] = {}
    com_termo: dict[int, list[int]] = defaultdict(list)
    for i in faixas["termo_de_obra"]:
        com_termo[grupos[i]].append(i)
    for membros in com_termo.values():
        escolhidos = sorteio.sample(membros, min(POR_GRUPO, len(membros)))
        pesos |= _pesos(escolhidos, membros, vezes)
    for faixa, quantidade in (("vizinhanca", vizinhanca), ("resto", resto)):
        escolhidos = sorteio.sample(faixas[faixa], min(quantidade, len(faixas[faixa])))
        pesos |= _pesos(escolhidos, faixas[faixa], vezes)

    # grupos em ordem sorteada, com os parecidos juntos: fica mais fácil responder igual
    posicao = {grupo: sorteio.random() for grupo in sorted({grupos[i] for i in pesos})}
    ordem = sorted(pesos, key=lambda i: (posicao[grupos[i]], i))
    return [
        Sorteado(n, **asdict(candidatos[i]), grupo=grupos[i], faixa=faixa, peso=round(pesos[i], 4))
        for n, i in enumerate(ordem, start=1)
        for faixa in [faixa_de(candidatos[i].objeto)]
    ]


def _pesos(escolhidos: list[int], todos: list[int], vezes: list[int]) -> dict[int, float]:
    """Divide entre os escolhidos os contratos de todos, sem mudar o total."""
    representados = sum(vezes[i] for i in todos)
    nos_escolhidos = sum(vezes[i] for i in escolhidos)
    return {i: vezes[i] * representados / nos_escolhidos for i in escolhidos}


def salvar(sorteados: list[Sorteado], amostra: Path, planilha: Path) -> None:
    """Grava a amostra completa e, à parte, a planilha que a pessoa preenche.

    A planilha não leva digest nem data, que o Excel transformaria em outra coisa, nem a faixa,
    que entregaria o que a palavra-chave acha.
    """
    amostra.write_text(
        "".join(json.dumps(asdict(s), ensure_ascii=False) + "\n" for s in sorteados),
        encoding="utf-8",
        newline="\n",
    )
    # ponto e vírgula e BOM: é assim que o Excel em português abre com colunas e acentos certos
    with planilha.open("w", encoding="utf-8-sig", newline="") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        escritor.writerow(["n", "categoria", "objeto", "observacao"])
        escritor.writerows([s.n, "", s.objeto, ""] for s in sorteados)


def ler_amostra(caminho: Path) -> list[Sorteado]:
    with caminho.open(encoding="utf-8") as arquivo:
        return [Sorteado(**json.loads(linha)) for linha in arquivo]


@dataclass(frozen=True)
class Respostas:
    categorias: dict[int, str]  # só os já rotulados, pelo número do caso
    problemas: list[str]


def ler_respostas(planilha: Path, amostra: list[Sorteado]) -> Respostas:
    """Lê a planilha preenchida. Aceita o número ou o nome da categoria."""
    objetos = {s.n: s.objeto for s in amostra}
    aceitos = {str(i): nome for i, nome in enumerate(CATEGORIAS, start=1)}
    aceitos |= {nome: nome for nome in CATEGORIAS}

    categorias: dict[int, str] = {}
    problemas: list[str] = []
    vistos: set[int] = set()
    for posicao, linha in enumerate(_linhas(planilha), start=2):
        numero = (linha.get("n") or "").strip()
        if not numero.isdigit() or int(numero) not in objetos:
            problemas.append(f"linha {posicao}: n {numero!r} não existe na amostra")
            continue
        n = int(numero)
        if n in vistos:
            problemas.append(f"caso {n}: aparece mais de uma vez")
            continue
        vistos.add(n)
        if _comparavel(linha.get("objeto") or "") != _comparavel(objetos[n]):
            problemas.append(
                f"caso {n}: o objeto não é o da amostra; a linha pode ter sido trocada"
            )
            continue
        resposta = (linha.get("categoria") or "").strip().lower()
        if resposta in aceitos:
            categorias[n] = aceitos[resposta]
        elif resposta:
            problemas.append(f"caso {n}: categoria {resposta!r} não existe")
    problemas += [f"caso {n}: sumiu da planilha" for n in sorted(objetos.keys() - vistos)]
    return Respostas(categorias, problemas)


def _comparavel(objeto: str) -> str:
    """O Excel pode trocar por "?" um caractere que não conhece; isso não é linha trocada."""
    return " ".join(objeto.encode("cp1252", "replace").decode("cp1252").split())


def _linhas(planilha: Path) -> Iterable[dict[str, str]]:
    conteudo = planilha.read_bytes()
    try:
        texto = conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:  # "CSV (separado por vírgulas)" do Excel grava nesta codificação
        texto = conteudo.decode("cp1252")
    separador = ";" if ";" in texto.split("\n", 1)[0] else ","
    return csv.DictReader(texto.splitlines(), delimiter=separador)


def andamento(amostra: list[Sorteado], respostas: Respostas) -> str:
    contagem = Counter(respostas.categorias.values())
    linhas = [
        f"{len(respostas.categorias)} de {len(amostra)} rotulados",
        "",
        "| Categoria | Rotulados |",
        "|---|---|",
        *(f"| `{categoria}` | {contagem[categoria]} |" for categoria in CATEGORIAS),
    ]
    por_grupo: dict[int, list[int]] = defaultdict(list)
    for caso in amostra:
        if caso.n in respostas.categorias:
            por_grupo[caso.grupo].append(caso.n)
    divergentes = [
        ", ".join(f"{n} {respostas.categorias[n]}" for n in casos)
        for casos in por_grupo.values()
        if len({respostas.categorias[n] for n in casos}) > 1
    ]
    if divergentes:
        linhas += ["", "Parecidos com categorias diferentes, que podem estar certos:"]
        linhas += [f"- {casos}" for casos in divergentes]
    if respostas.problemas:
        linhas += ["", "Para corrigir na planilha:", *(f"- {p}" for p in respostas.problemas)]
    return "\n".join(linhas)
