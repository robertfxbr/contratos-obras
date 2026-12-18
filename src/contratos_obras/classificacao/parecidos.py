"""Junta objetos quase idênticos.

O mesmo contrato sai para dezenas de escolas, mudando só o nome. Se um ficasse no treino e outro
no teste, o classificador acertaria por já ter visto a resposta.
"""

from __future__ import annotations

import re

from scipy.sparse.csgraph import connected_components
from sklearn.feature_extraction.text import TfidfVectorizer

from contratos_obras.banco.nomes import chave

# Com 0,6 as reformas de escola ficam juntas. Juntar demais só deixa o teste mais difícil;
# juntar de menos infla o resultado.
SEMELHANCA = 0.6


def sem_numeros(objeto: str) -> str:
    """Número de contrato, lote e pregão mudam sempre e esconderiam a semelhança."""
    return " ".join(p for p in chave(objeto).lower().split() if not re.search(r"\d", p))


def criar_vetorizador() -> TfidfVectorizer:
    return TfidfVectorizer(
        ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"\S+", preprocessor=sem_numeros
    )


def agrupar(objetos: list[str]) -> list[int]:
    """O número do grupo de cada objeto. Se A parece com B e B com C, os três ficam juntos."""
    vetores = criar_vetorizador().fit_transform(objetos)
    parecidos = (vetores @ vetores.T) >= SEMELHANCA
    return connected_components(parecidos, directed=False)[1].tolist()
