import re
from pathlib import Path

import pytest
from sqlalchemy import select

from contratos_obras import cli
from contratos_obras.classificacao import medir as m
from contratos_obras.classificacao.gravar import classificar_contratos
from contratos_obras.classificacao.modelo import Variante, criar_modelo
from contratos_obras.classificacao.palavras import classificar_por_palavras
from contratos_obras.classificacao.rotulos import CATEGORIAS, Sorteado, ler_amostra, ler_respostas

AVALIACAO = Path(__file__).parents[1] / "avaliacao"


@pytest.mark.parametrize(
    ("objeto", "categoria"),
    [
        ("Construção de creche no bairro Tatuquara", "obra_nova"),
        ("Reforma do telhado da escola", "reforma_manutencao"),
        ("Pavimentação asfáltica da rua, com drenagem", "infraestrutura_viaria"),
        ("Elaboração de projeto executivo para a construção de ponte", "projeto_engenharia"),
        ("Serviços de engenharia para poda de árvores", "nao_obra"),
        ("Serviços de copa com mão de obra dedicada", "nao_obra"),
        ("Aquisição de sagu. Secretaria Municipal de Obras Públicas", "nao_obra"),
    ],
)
def test_palavras_seguem_a_ordem_do_guia(objeto, categoria):
    assert classificar_por_palavras(objeto) == categoria


def test_variante_corta_numero_stop_word_e_final_da_palavra():
    objeto = "Contrato nº 27.351: reformas das ESCOLAS, lote 01"
    crua = Variante(tira_stop_words=False, usa_stemming=False).palavras(objeto)
    tratada = Variante(tira_stop_words=True, usa_stemming=True).palavras(objeto)

    assert "das" in crua and "escolas" in crua and "das" not in tratada
    assert tratada[-3:] == Variante(True, True).palavras("reforma escola lote")
    assert not any(c.isdigit() for palavra in crua for c in palavra)


def test_modelo_aprende_com_os_exemplos():
    objetos = ["reforma de escola", "reforma de creche", "compra de atum", "compra de sagu"]
    modelo = criar_modelo(Variante(True, True)).fit(objetos, ["obra", "obra", "nao", "nao"])
    assert list(modelo.predict(["reformas de posto", "compra de leite"])) == ["obra", "nao"]


def caso(n: int, data: str, grupo: int) -> Sorteado:
    return Sorteado(n, str(n), data, "x", grupo, "resto", 1.0)


def test_separacao_nao_deixa_parecidos_dos_dois_lados():
    partes = m.separar(
        [
            caso(1, "2026-07-31", 1),
            caso(2, m.CORTE, 1),
            caso(3, m.CORTE, 2),
            caso(4, "2026-01-02", 3),
        ]
    )
    assert [[s.n for s in p] for p in (partes.treino, partes.teste, partes.repetidos)] == [
        [1, 4],
        [3],
        [2],
    ]


def test_peso_muda_a_nota():
    certos, previstos = ["obra_nova", "nao_obra"], ["nao_obra", "nao_obra"]
    assert m.f1_macro(certos, previstos, [1, 99]) > m.f1_macro(certos, previstos)


def test_rotulos_publicados_estao_completos_e_sem_cpf():
    amostra = ler_amostra(AVALIACAO / "rotulos_amostra.jsonl")
    respostas = ler_respostas(AVALIACAO / "rotulos.csv", amostra)
    assert respostas.problemas == []
    assert len(respostas.categorias) == len(amostra)
    assert set(respostas.categorias.values()) == set(CATEGORIAS)
    assert not any(re.search(r"\d{3}\.\d{3}\.\d{3}-\d{2}", s.objeto) for s in amostra)


def test_medir_escreve_o_relatorio_e_reprova_abaixo_do_minimo(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(m, "REPETICOES", 1)
    monkeypatch.setattr(cli, "ROTULOS", AVALIACAO / "rotulos.csv")
    monkeypatch.setattr(cli, "AMOSTRA_DE_ROTULOS", AVALIACAO / "rotulos_amostra.jsonl")
    monkeypatch.setattr(cli, "RELATORIO_DA_CLASSIFICACAO", tmp_path / "r.md")
    monkeypatch.setattr(cli, "ROTULOS_CONFERIDOS", tmp_path / "nenhum.jsonl")

    assert cli.main(["medir-classificador", "--escrever", "--minimo", "0.99"]) == 1

    texto = (tmp_path / "r.md").read_text(encoding="utf-8")
    assert "sem conferência humana" in texto
    assert texto.count("(escolhida)") == 1
    assert "abaixo do mínimo" in capsys.readouterr().err


def test_medir_recusa_planilha_incompleta(tmp_path, monkeypatch):
    planilha = tmp_path / "rotulos.csv"
    texto = (AVALIACAO / "rotulos.csv").read_text(encoding="utf-8-sig")
    planilha.write_text(texto.replace("1;nao_obra;", "1;;", 1), encoding="utf-8-sig")
    monkeypatch.setattr(cli, "ROTULOS", planilha)
    monkeypatch.setattr(cli, "AMOSTRA_DE_ROTULOS", AVALIACAO / "rotulos_amostra.jsonl")
    with pytest.raises(SystemExit, match="incompletos"):
        cli.main(["medir-classificador"])


def test_grava_rotulo_regra_e_deixa_nulo_sem_objeto(sessao):
    from datetime import date

    from contratos_obras.banco.modelos import Contrato, Diario

    diario = Diario(
        data=date(2026, 8, 1), url_pdf="http://x/1.pdf", url_texto="http://x/1.txt", hash_texto="h"
    )
    objetos = {
        "a": "Contrato nº 1 de reforma de escola",
        "irmao": "Contrato nº 2 de reforma de escola",
        "b": "Reforma de creche",
        "c": None,
    }
    sessao.add_all(
        Contrato(digest=d, diario=diario, objeto=o, valor_e_teto=False) for d, o in objetos.items()
    )
    sessao.flush()

    classificar_contratos(sessao, {objetos["a"]: "obra_nova"})
    sessao.flush()

    gravados = {c.digest: c for c in sessao.scalars(select(Contrato))}
    for digest in ("a", "irmao"):
        contrato = gravados[digest]
        assert (contrato.categoria, contrato.classificado_por) == ("obra_nova", "rotulo")
    assert gravados["b"].categoria == "reforma_manutencao"
    assert gravados["b"].classificado_por == "palavras-chave"
    assert gravados["c"].categoria is None


def test_comando_classificar_conta_por_categoria(url_de_teste, motor, monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", url_de_teste)
    monkeypatch.setattr(cli, "ROTULOS", AVALIACAO / "rotulos.csv")
    monkeypatch.setattr(cli, "AMOSTRA_DE_ROTULOS", AVALIACAO / "rotulos_amostra.jsonl")
    assert cli.main(["classificar"]) == 0
    assert "| `obra_nova` | 0 |" in capsys.readouterr().out
