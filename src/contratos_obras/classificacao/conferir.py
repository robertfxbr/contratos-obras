"""Página em que uma pessoa confere os rótulos, e a volta das respostas para a planilha.

A pessoa responde antes de ver o rótulo. Se ele viesse marcado, concordar seria o caminho fácil.
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass
from importlib.resources import files
from pathlib import Path

from sklearn.metrics import cohen_kappa_score

from contratos_obras.classificacao.medir import separar
from contratos_obras.classificacao.rotulos import CATEGORIAS, Sorteado, ler_planilha

NOMES = {
    "obra_nova": ("Obra nova", "construir ou ampliar o que não existia"),
    "reforma_manutencao": (
        "Reforma ou manutenção",
        "consertar ou conservar algo fixo que já existe",
    ),
    "infraestrutura_viaria": (
        "Infraestrutura viária",
        "pista, calçada, ponte, estação, sinalização",
    ),
    "projeto_engenharia": ("Projeto de engenharia", "projeto, estudo, laudo, consultoria"),
    "nao_obra": ("Não é obra", "todo o resto"),
}


@dataclass(frozen=True)
class Conferido:
    n: int
    antes: str  # o rótulo do modelo de linguagem
    primeira: str  # a resposta da pessoa, sem ver o rótulo
    final: str


def pagina(amostra: list[Sorteado], planilha: Path) -> str:
    """Dúvidas primeiro, depois o teste, que decide a nota, e por fim o treino."""
    linhas = {int(linha["n"]): linha for linha in ler_planilha(planilha)}
    no_teste = {s.n for s in separar(amostra).teste}

    def parte(n: int) -> str:
        if linhas[n]["observacao"]:
            return "Parte 1, casos de dúvida"
        return "Parte 2, resto do teste" if n in no_teste else "Parte 3, o que sobrou"

    casos = [
        {
            "n": s.n,
            "objeto": s.objeto,
            "rotulo": linhas[s.n]["categoria"],
            "observacao": linhas[s.n]["observacao"],
            "parte": parte(s.n),
        }
        for s in amostra
    ]
    casos.sort(key=lambda caso: (caso["parte"], caso["n"]))
    categorias = [{"id": c, "nome": NOMES[c][0], "dica": NOMES[c][1]} for c in CATEGORIAS]
    em_json = json.dumps({"casos": casos, "categorias": categorias}, ensure_ascii=False)
    modelo = files("contratos_obras.classificacao").joinpath("conferir.html")
    # "</" dentro do JSON fecharia a tag script antes da hora
    return modelo.read_text(encoding="utf-8").replace("__DADOS__", em_json.replace("</", "<\\/"))


def ler_conferidos(caminho: Path) -> list[Conferido]:
    if not caminho.exists():
        return []
    with caminho.open(encoding="utf-8") as arquivo:
        return [Conferido(**json.loads(linha)) for linha in arquivo]


def aplicar(respostas: Path, planilha: Path, registro: Path) -> list[Conferido]:
    """Troca os rótulos pelos conferidos e guarda o que havia antes.

    Pode ser repetido com um arquivo mais completo: o rótulo original não se perde.
    """
    linhas = ler_planilha(planilha)
    por_caso = {int(linha["n"]): linha for linha in linhas}
    conferidos = {c.n: c for c in ler_conferidos(registro)}
    for texto in respostas.read_text(encoding="utf-8").splitlines():
        dado = json.loads(texto)
        n = dado["n"]
        if n not in por_caso or not {dado["primeira"], dado["final"]} <= set(CATEGORIAS):
            raise ValueError(f"resposta que não é desta amostra: {texto}")
        antes = conferidos[n].antes if n in conferidos else por_caso[n]["categoria"]
        conferidos[n] = Conferido(n, antes, dado["primeira"], dado["final"])
        por_caso[n]["categoria"] = dado["final"]

    with planilha.open("w", encoding="utf-8-sig", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, list(linhas[0]), delimiter=";")
        escritor.writeheader()
        escritor.writerows(linhas)
    em_ordem = [conferidos[n] for n in sorted(conferidos)]
    registro.write_text(
        "".join(json.dumps(asdict(c)) + "\n" for c in em_ordem), encoding="utf-8", newline="\n"
    )
    return em_ordem


def resumo(conferidos: list[Conferido], total: int) -> list[str]:
    """Quantos rótulos uma pessoa conferiu e o quanto ela concordou antes de vê-los."""
    origem = "Os rótulos foram dados por um modelo de linguagem"
    if not conferidos:
        return [
            f"{origem}, sem conferência humana. As notas",
            "dizem o quanto cada classificador concorda com ele.",
        ]
    iguais = sum(c.antes == c.primeira for c in conferidos)
    mudados = sum(c.antes != c.final for c in conferidos)
    linhas = [
        f"{origem}. Uma pessoa conferiu {len(conferidos)} dos {total}",
        "e respondeu antes de ver o rótulo.",
        "",
        f"- Concordância na primeira resposta: {iguais} de {len(conferidos)}",
        f"- Rótulos trocados depois da conferência: {mudados}",
    ]
    if len({c.antes for c in conferidos} | {c.primeira for c in conferidos}) > 1:
        kappa = cohen_kappa_score([c.antes for c in conferidos], [c.primeira for c in conferidos])
        linhas.append(f"- Kappa de Cohen, que desconta o acaso: {kappa:.2f}".replace(".", ","))
    return linhas
