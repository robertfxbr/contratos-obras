"""Limite de requisições por minuto e por endereço."""

from __future__ import annotations

import time
from collections import Counter
from collections.abc import Callable


class Limite:
    """Conta por minuto cheio, na memória.

    Serve para um processo só. Com vários, cada um teria a sua conta, e seria preciso um Redis.
    """

    def __init__(self, por_minuto: int, relogio: Callable[[], float] = time.time) -> None:
        self.por_minuto = por_minuto
        self._relogio = relogio
        self._minuto = 0
        self._contagem: Counter[str] = Counter()

    def espera(self, endereco: str) -> int:
        """Segundos até poder pedir de novo. Zero é pode passar."""
        agora = self._relogio()
        if int(agora // 60) != self._minuto:
            self._minuto = int(agora // 60)
            self._contagem.clear()  # também evita guardar endereços para sempre
        self._contagem[endereco] += 1
        if self._contagem[endereco] <= self.por_minuto:
            return 0
        return 60 - int(agora % 60)
