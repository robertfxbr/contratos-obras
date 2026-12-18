"""Validação de CNPJ, adaptada de https://github.com/robertfxbr/extrato-contratos."""

from __future__ import annotations

import re

CNPJ = re.compile(r"\d{2}\.?\s?\d{3}\.?\s?\d{3}\s?/\s?\d{4}\s?-\s?\d{2}")
PESOS = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]


def cnpj_valido(digitos: str) -> bool:
    """Confere os dois dígitos verificadores."""
    if len(digitos) != 14 or len(set(digitos)) == 1:
        return False
    for tamanho in (12, 13):
        # para o primeiro dígito os pesos começam em 5; para o segundo, em 6
        soma = sum(int(d) * p for d, p in zip(digitos, PESOS[13 - tamanho :], strict=False))
        resto = soma % 11
        if int(digitos[tamanho]) != (0 if resto < 2 else 11 - resto):
            return False
    return True


def normalizar_cnpj(texto: str) -> str | None:
    """Só os 14 dígitos, ou None se não houver CNPJ válido no texto."""
    for achado in CNPJ.finditer(texto):
        digitos = re.sub(r"\D", "", achado.group())
        if cnpj_valido(digitos):
            return digitos
    return None
