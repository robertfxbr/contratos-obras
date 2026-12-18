"""Compara os classificadores com os rótulos e escreve o relatório."""

from __future__ import annotations

import random
from collections import defaultdict
from dataclasses import dataclass

from sklearn.metrics import confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict

from contratos_obras.classificacao.modelo import VARIANTES, Variante, criar_modelo
from contratos_obras.classificacao.palavras import classificar_por_palavras
from contratos_obras.classificacao.rotulos import CATEGORIAS, Sorteado

# Escolhida antes de medir: deixa cerca de metade de cada lado e oito ou mais de cada categoria.
CORTE = "2026-08-01"
REPETICOES = 5  # a validação cruzada muda com o sorteio das partes; a média balança menos


@dataclass(frozen=True)
class Separacao:
    treino: list[Sorteado]
    teste: list[Sorteado]
    repetidos: list[Sorteado]  # depois do corte, mas parecidos com algum do treino


PALAVRAS = "palavras-chave"


def separar(amostra: list[Sorteado]) -> Separacao:
    """Treina no passado e testa no futuro, sem objeto parecido dos dois lados."""
    treino = [s for s in amostra if s.data < CORTE]
    vistos = {s.grupo for s in treino}
    depois = [s for s in amostra if s.data >= CORTE]
    return Separacao(
        treino,
        [s for s in depois if s.grupo not in vistos],
        [s for s in depois if s.grupo in vistos],
    )


def f1_macro(certos: list[str], previstos: list[str], pesos: list[float] | None = None) -> float:
    return f1_score(
        certos,
        previstos,
        labels=CATEGORIAS,
        average="macro",
        zero_division=0,
        sample_weight=pesos,
    )


def validar(variante: Variante, treino: list[Sorteado], rotulos: dict[int, str]) -> float:
    """F1 macro em validação cruzada só no treino. É o que escolhe a variante."""
    objetos, certos = [s.objeto for s in treino], [rotulos[s.n] for s in treino]
    notas = []
    for semente in range(REPETICOES):
        partes = StratifiedGroupKFold(5, shuffle=True, random_state=semente)
        previstos = cross_val_predict(
            criar_modelo(variante), objetos, certos, groups=[s.grupo for s in treino], cv=partes
        )
        notas.append(f1_macro(certos, list(previstos)))
    return sum(notas) / len(notas)


def intervalo_da_diferenca(
    teste: list[Sorteado], certos: list[str], um: list[str], outro: list[str], vezes: int = 1000
) -> tuple[float, float]:
    """Intervalo de 95% de F1(um) - F1(outro), sorteando grupos de novo com reposição."""
    grupos: dict[int, list[int]] = defaultdict(list)
    for i, caso in enumerate(teste):
        grupos[caso.grupo].append(i)
    membros, sorteio = list(grupos.values()), random.Random(0)
    diferencas = []
    for _ in range(vezes):
        ids = [i for grupo in sorteio.choices(membros, k=len(membros)) for i in grupo]
        certo = [certos[i] for i in ids]
        diferencas.append(
            f1_macro(certo, [um[i] for i in ids]) - f1_macro(certo, [outro[i] for i in ids])
        )
    diferencas.sort()
    return diferencas[int(vezes * 0.025)], diferencas[int(vezes * 0.975) - 1]


@dataclass(frozen=True)
class Medicao:
    partes: Separacao
    rotulos: dict[int, str]
    validacao: dict[Variante, float]
    escolhida: Variante
    previstos: dict[str, dict[int, str]]  # nome do classificador -> caso -> categoria

    def f1(self, nome: str) -> float:
        return f1_macro(*self.pares(nome, self.partes.teste))

    def pares(self, nome: str, casos: list[Sorteado]) -> tuple[list[str], list[str]]:
        return [self.rotulos[s.n] for s in casos], [self.previstos[nome][s.n] for s in casos]


def medir(amostra: list[Sorteado], rotulos: dict[int, str]) -> Medicao:
    partes = separar(amostra)
    validacao = {v: validar(v, partes.treino, rotulos) for v in VARIANTES}
    escolhida = max(VARIANTES, key=validacao.__getitem__)

    depois = partes.teste + partes.repetidos
    objetos = [s.objeto for s in depois]
    previstos = {PALAVRAS: {s.n: classificar_por_palavras(s.objeto) for s in amostra}}
    for variante in VARIANTES:
        modelo = criar_modelo(variante)
        modelo.fit([s.objeto for s in partes.treino], [rotulos[s.n] for s in partes.treino])
        saida = modelo.predict(objetos)
        previstos[str(variante)] = dict(zip([s.n for s in depois], saida, strict=True))
    return Medicao(partes, rotulos, validacao, escolhida, previstos)


def relatorio(medicao: Medicao) -> str:
    partes, modelo = medicao.partes, str(medicao.escolhida)
    depois = partes.teste + partes.repetidos
    pesos = [s.peso for s in depois]
    certos, por_palavras = medicao.pares(PALAVRAS, partes.teste)
    por_modelo = medicao.pares(modelo, partes.teste)[1]
    baixo, alto = intervalo_da_diferenca(partes.teste, certos, por_palavras, por_modelo)
    cabe_no_acaso = baixo <= 0 <= alto

    linhas = [
        "# Resultado da classificação",
        "",
        "Gerado por `python -m contratos_obras medir-classificador --escrever`. Não edite à mão.",
        "",
        "Os rótulos foram dados por um modelo de linguagem, sem conferência humana. As notas",
        "dizem o quanto cada classificador concorda com ele.",
        "",
        f"- Treino: {len(partes.treino)} objetos publicados antes de {CORTE}",
        f"- Teste: {len(partes.teste)} publicados depois, de grupos que o treino não viu",
        f"- Fora do teste: {len(partes.repetidos)} publicados depois, de grupos que o treino viu",
        "",
        "## Comparação",
        "",
        "| Classificador | F1 macro, validação no treino | F1 macro, teste |",
        "|---|---|---|",
        f"| Palavras-chave | não se aplica | {_n(medicao.f1(PALAVRAS))} |",
        *(
            f"| TF-IDF, {v}{' (escolhida)' if v == medicao.escolhida else ''} "
            f"| {_n(nota)} | {_n(medicao.f1(str(v)))} |"
            for v, nota in medicao.validacao.items()
        ),
        "",
        "A variante do TF-IDF é escolhida pela validação, sem olhar o teste.",
        "",
        f"Palavras-chave menos TF-IDF escolhido: {_n(medicao.f1(PALAVRAS) - medicao.f1(modelo))}, "
        f"com intervalo de 95% de {_n(baixo)} a {_n(alto)}. "
        + ("A diferença cabe no acaso." if cabe_no_acaso else "A diferença não cabe no acaso."),
        "",
        "## Por categoria, no teste",
        "",
        *_por_categoria("Palavras-chave", certos, por_palavras),
        "",
        *_por_categoria("TF-IDF escolhido", certos, por_modelo),
        "",
        "## Matriz de confusão das palavras-chave, no teste",
        "",
        "Linha é o rótulo, coluna é o que o classificador disse.",
        "",
        "| | " + " | ".join(f"`{c}`" for c in CATEGORIAS) + " |",
        "|---" * (len(CATEGORIAS) + 1) + "|",
        *(
            f"| `{categoria}` | " + " | ".join(map(str, linha)) + " |"
            for categoria, linha in zip(
                CATEGORIAS, confusion_matrix(certos, por_palavras, labels=CATEGORIAS), strict=True
            )
        ),
        "",
        "## Estimativa na distribuição real",
        "",
        f"Os {len(depois)} objetos depois do corte, com os repetidos, representam "
        f"{sum(pesos):.0f} contratos.",
        "Cada um conta pelo número de contratos que representa.",
        "",
        "| Classificador | F1 macro | Acerto |",
        "|---|---|---|",
    ]
    for titulo, nome in (("Palavras-chave", PALAVRAS), ("TF-IDF escolhido", modelo)):
        certos, previstos = medicao.pares(nome, depois)
        certa = sum(p for c, q, p in zip(certos, previstos, pesos, strict=True) if c == q)
        nota = f1_macro(certos, previstos, pesos)
        linhas.append(f"| {titulo} | {_n(nota)} | {_n(100 * certa / sum(pesos), 1)}% |")
    linhas += ["", *_por_categoria("Palavras-chave", *medicao.pares(PALAVRAS, depois), pesos)]
    return "\n".join(linhas) + "\n"


def _n(valor: float, casas: int = 2) -> str:
    return f"{valor:.{casas}f}".replace(".", ",")


def _por_categoria(
    titulo: str, certos: list[str], previstos: list[str], pesos: list[float] | None = None
) -> list[str]:
    medidas = precision_recall_fscore_support(
        certos, previstos, labels=CATEGORIAS, average=None, zero_division=0, sample_weight=pesos
    )
    return [
        f"| {titulo} | Precisão | Revocação | F1 | {'Contratos' if pesos else 'Casos'} |",
        "|---|---|---|---|---|",
        *(
            f"| `{c}` | {_n(p)} | {_n(r)} | {_n(f)} | {quantos:.0f} |"
            for c, p, r, f, quantos in zip(CATEGORIAS, *medidas, strict=True)
        ),
    ]
