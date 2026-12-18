import pytest
from conferir_fonte import contar_distintos, medir, objeto_de_obra, um_por_mes

from contratos_obras.extracao.fatiar import fatiar


def extrato(objeto: str, valor: str = "R$ 10,00") -> str:
    return (
        f"Partes: MUNICÍPIO DE CURITIBA. ACME LTDA. Objeto: {objeto} "
        f"Data de Assinatura: 01.12.2026. Valor Global: {valor}. "
    )


@pytest.mark.parametrize(
    ("objeto", "esperado"),
    [
        ("Contrato nº 1 de empreitada de obras.", True),
        ("Contrato nº 2 de fornecimento de mão de obra para copa.", False),
        ("Contrato nº 3 com a Secretaria Municipal de Obras Públicas", False),
        ("Contrato nº 4 para aquisição de macarrão.", False),
    ],
)
def test_termo_de_obra(objeto, esperado):
    assert (objeto_de_obra(fatiar(extrato(objeto))[0]) is not None) is esperado


def test_objetos_que_so_mudam_o_numero_contam_uma_vez():
    quadras = "Contrato nº {} de revitalização das quadras esportivas das escolas municipais."

    assert contar_distintos([quadras.format(1), quadras.format(2), "Locação de imóvel."]) == 2


def test_medir_nao_conta_o_mesmo_bloco_duas_vezes():
    texto = extrato("Contrato nº 1 de empreitada de obras.", "Até R$ 10,00")
    medida = medir([texto, texto])

    assert medida["Diários lidos"] == 2
    assert medida["Blocos únicos"] == 1
    assert medida["Blocos com valor em R$"] == 1
    assert medida['Blocos com "Até R$"'] == 1
    assert medida["Blocos com termo de obra"] == 1


def test_conta_contrato_em_formato_que_o_fatiador_nao_le():
    urbs = "Contratante: URBS S.A. Contratada: ACME LTDA. Objeto: Serviços de engenharia. "
    medida = medir([urbs + extrato("Contrato nº 1 de chá.")])

    assert medida["Blocos únicos"] == 1
    assert medida["Fora do fatiador: URBS e outros (Contratante/Contratada)"] == 1


def test_um_por_mes_pega_o_diario_do_meio():
    datas = ["2026-02-03", "2026-01-30", "2026-01-15", "2026-01-02"]

    assert [d["date"] for d in um_por_mes([{"date": d} for d in datas])] == [
        "2026-01-15",
        "2026-02-03",
    ]
