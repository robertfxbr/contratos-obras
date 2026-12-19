"""Exporta contratos para Excel."""

from __future__ import annotations

from io import BytesIO

from xlsxwriter import Workbook

from contratos_obras.api.esquemas import AVISO_DE_VALORES, ContratoResumido, Filtros

LIMITE = 2000
LARGURAS = {"objeto": 80, "orgao": 32, "contratada": 40, "categoria": 22, "diario": 40}
OPCOES = {
    "in_memory": True,
    "strings_to_formulas": False,  # texto que começa com "=" não pode virar fórmula
    "strings_to_urls": False,  # o Excel aceita um número limitado de links por aba
    "default_date_format": "yyyy-mm-dd",
}


def gerar(contratos: list[ContratoResumido], filtros: Filtros, total: int) -> bytes:
    saida = BytesIO()
    with Workbook(saida, OPCOES) as arquivo:
        negrito = arquivo.add_format({"bold": True})

        aba = arquivo.add_worksheet("Contratos")
        colunas = list(ContratoResumido.model_fields)
        for posicao, coluna in enumerate(colunas):
            aba.set_column(posicao, posicao, LARGURAS.get(coluna, 16))
        aba.freeze_panes(1, 0)
        aba.write_row(0, 0, colunas, negrito)
        for linha, contrato in enumerate(contratos, start=1):
            valores = dict(contrato)
            valores["valor_e_teto"] = "sim" if contrato.valor_e_teto else "não"
            aba.write_row(linha, 0, [valores[coluna] for coluna in colunas])

        sobre = arquivo.add_worksheet("Sobre")
        sobre.set_column(0, 0, 24, negrito)
        sobre.set_column(1, 1, 100)
        usados = filtros.model_dump(mode="json", exclude_none=True)
        informacoes = [
            ("Contratos encontrados", total),
            ("Contratos na planilha", len(contratos)),
            *((f"Filtro: {nome}", str(valor)) for nome, valor in usados.items()),
            ("Valores", AVISO_DE_VALORES),
            ("Fonte", "Diário Oficial de Curitiba, pelo Querido Diário (queridodiario.ok.org.br)"),
        ]
        for linha, informacao in enumerate(informacoes):
            sobre.write_row(linha, 0, informacao)
    return saida.getvalue()
