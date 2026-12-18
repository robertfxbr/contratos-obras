"""Exporta contratos para Excel."""

from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font

from contratos_obras.api.esquemas import AVISO_DE_VALORES, ContratoResumido, Filtros

LIMITE = 2000
LARGURAS = {"objeto": 80, "orgao": 32, "contratada": 40, "categoria": 22, "diario": 40}


def gerar(contratos: list[ContratoResumido], filtros: Filtros, total: int) -> bytes:
    arquivo = Workbook(write_only=True)
    aba = arquivo.create_sheet("Contratos")

    def celula(valor, *, negrito: bool = False) -> WriteOnlyCell:
        if not isinstance(valor, str):
            return WriteOnlyCell(aba, value=valor)
        feita = WriteOnlyCell(aba, value=ILLEGAL_CHARACTERS_RE.sub("", valor))
        feita.data_type = "s"  # texto que começa com "=" não pode virar fórmula
        if negrito:
            feita.font = Font(bold=True)
        return feita

    colunas = list(ContratoResumido.model_fields)
    for posicao, coluna in enumerate(colunas):
        aba.column_dimensions[chr(ord("A") + posicao)].width = LARGURAS.get(coluna, 16)
    aba.freeze_panes = "A2"
    aba.append([celula(coluna, negrito=True) for coluna in colunas])
    for contrato in contratos:
        linha = contrato.model_dump() | {"valor_e_teto": "sim" if contrato.valor_e_teto else "não"}
        aba.append([celula(linha[coluna]) for coluna in colunas])

    sobre = arquivo.create_sheet("Sobre")
    sobre.column_dimensions["A"].width = 24
    sobre.column_dimensions["B"].width = 100
    usados = filtros.model_dump(mode="json", exclude_none=True)
    for nome, valor in [
        ("Contratos encontrados", total),
        ("Contratos na planilha", len(contratos)),
        *((f"Filtro: {nome}", str(valor)) for nome, valor in usados.items()),
        ("Valores", AVISO_DE_VALORES),
        ("Fonte", "Diário Oficial de Curitiba, pelo Querido Diário (queridodiario.ok.org.br)"),
    ]:
        sobre.append([celula(nome, negrito=True), celula(valor)])

    saida = BytesIO()
    arquivo.save(saida)
    return saida.getvalue()
