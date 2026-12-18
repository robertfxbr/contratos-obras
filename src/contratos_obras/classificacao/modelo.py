"""TF-IDF com regressão logística, com ou sem stop words e stemming."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

import snowballstemmer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline

from contratos_obras.banco.nomes import chave

STOP_WORDS = frozenset(
    re.findall(
        r"\w+",
        "a ao aos as com da das de do dos e em entre na nas no nos o os ou para pela pelas pelo "
        "pelos por que se sem seu seus sob sobre sua suas um uma",
    )
)
_radical = lru_cache(maxsize=None)(snowballstemmer.stemmer("portuguese").stemWord)


@dataclass(frozen=True)
class Variante:
    tira_stop_words: bool
    usa_stemming: bool

    def __str__(self) -> str:
        com = {True: "com", False: "sem"}
        return (
            f"{com[self.tira_stop_words]} filtro de stop words, {com[self.usa_stemming]} stemming"
        )

    def palavras(self, objeto: str) -> list[str]:
        """Corta em palavras e descarta as que têm número, que só identificam o contrato."""
        saida: list[str] = []
        for pedaco in objeto.lower().replace("-", " ").split():
            palavra = pedaco.strip("“”\"'.,;:()/–")
            tem_numero = any(c.isdigit() for c in palavra)
            if tem_numero or (self.tira_stop_words and palavra in STOP_WORDS):
                continue
            # o stemmer precisa do acento para reconhecer "ção"; ele sai depois
            saida += chave(_radical(palavra) if self.usa_stemming else palavra).lower().split()
        return saida


VARIANTES = [Variante(stop, stem) for stop in (False, True) for stem in (False, True)]


def criar_modelo(variante: Variante) -> Pipeline:
    return make_pipeline(
        TfidfVectorizer(
            tokenizer=variante.palavras,
            token_pattern=None,
            lowercase=False,
            ngram_range=(1, 2),
            sublinear_tf=True,
        ),
        # balanced: sem isso, errar toda a categoria pequena sairia barato
        LogisticRegression(class_weight="balanced", max_iter=1000),
    )
