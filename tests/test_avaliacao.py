import json
from dataclasses import replace

import pytest

from contratos_obras import cli
from contratos_obras.avaliacao.conferencia import pagina, sortear
from contratos_obras.avaliacao.medir import CAMPOS, Caso, comparar, ler_casos, medir, relatorio
from contratos_obras.coleta.querido_diario import Diario, salvar_lista

TEXTO = (
    "Partes: MUNICÍPIO DE CURITIBA. ACME LTDA. Objeto: Contrato nº {n} de {assunto}. "
    "Data de Assinatura: 04.08.2026. Valor Global: R$ 10,00. "
)


def caso(**esperado) -> Caso:
    return Caso("c1", "http://x", TEXTO.format(n=1, assunto="obras"), "", esperado)


@pytest.mark.parametrize(
    ("esperado", "obtido", "resultado"),
    [
        ("Fundação Acme Ltda.", "FUNDACAO  ACME LTDA", "acerto"),
        (None, None, "acerto"),
        (False, False, "acerto"),
        ("689", "698", "errou"),
        ("689", None, "faltou"),
        (None, "2026-08-06", "inventou"),
    ],
)
def test_comparar(esperado, obtido, resultado):
    assert comparar(esperado, obtido) == resultado


def test_medir_conta_so_o_que_foi_conferido():
    placar = medir([caso(numero="1", valor="99.00", processo="01-1/2026", cnpj=None)])

    assert placar.taxa("numero") == 1.0
    assert placar.taxa("objeto") is None
    assert placar.taxa_geral == 0.5
    assert [(campo, tipo) for _, campo, tipo, *_ in placar.erros] == [
        ("valor", "errou"),
        ("processo", "faltou"),
    ]


def test_relatorio_lista_os_erros():
    texto = relatorio([caso(numero="1", valor="99.00", objeto="a|b" * 60)])

    assert "| `numero` | 100.0% | 1/1 |" in texto
    assert "| `cnpj` | ainda não conferido | 0/0 |" in texto
    assert "| `c1` | `valor` | errou | 99.00 | 10.00 |" in texto
    assert "a/ba/b" in texto and "..." in texto
    assert "Nenhum erro nos campos conferidos" in relatorio([caso(numero="1")])


def test_relatorio_nao_mistura_casos_novos_com_os_que_orientaram_as_regras():
    antigo = replace(caso(numero="1"), origem="desenvolvimento")
    novos, antigos = relatorio([antigo, caso(numero="2")]).split("## Casos que orientaram")

    assert "1 casos, **0.0%**" in novos
    assert "1 casos, **100.0%**" in antigos


@pytest.fixture
def projeto(tmp_path, monkeypatch):
    """Um projeto em miniatura: dois diários no disco e um gabarito com um caso."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "avaliacao").mkdir()
    (tmp_path / "dados" / "textos").mkdir(parents=True)
    diarios = [Diario(f"2026-01-0{n}", "pdf", f"http://x/{n}") for n in (1, 2)]
    for diario in diarios:
        blocos = [TEXTO.format(n=f"{diario.data[-1]}{i}", assunto="chá") for i in range(6)]
        blocos.append(TEXTO.format(n=f"{diario.data[-1]}9", assunto="obras de drenagem"))
        blocos.append(blocos[0])  # repetido
        blocos.append(TEXTO.format(n=8, assunto="aula").replace("ACME LTDA", "FULANO DE TAL"))
        (tmp_path / "dados" / "textos" / diario.arquivo).write_text("".join(blocos), "utf-8")
    salvar_lista(diarios, tmp_path / "dados" / "diarios.json")
    linha = {"id": "c1", "fonte": "http://x", "texto": TEXTO.format(n=1, assunto="obras")}
    linha |= {"cabecalho": "", "esperado": {"numero": "1", "valor": "99.00"}}
    (tmp_path / "avaliacao" / "gabarito.jsonl").write_text(json.dumps(linha) + "\n\n", "utf-8")
    return diarios


def test_sorteio_garante_obra_e_deixa_pessoa_fisica_de_fora(projeto, tmp_path):
    def sorteio(semente):
        pasta = tmp_path / "dados" / "textos"
        return sortear(projeto, pasta, quantidade=14, de_obra=2, semente=semente)

    casos = sorteio(1)
    textos = [c.texto for c in casos]

    assert len(textos) == len(set(textos)) == 14
    assert sum("drenagem" in t for t in textos) == 2
    assert not any("FULANO" in t for t in textos)
    assert casos == sorteio(1)


def test_avaliar_reprova_abaixo_do_minimo(projeto, tmp_path, capsys):
    assert cli.main(["avaliar", "--escrever", "--minimo", "0.5"]) == 0
    assert "99.00" in (tmp_path / "avaliacao" / "relatorio.md").read_text("utf-8")

    assert cli.main(["avaliar", "--minimo", "0.6"]) == 1
    assert "abaixo do mínimo" in capsys.readouterr().err


def test_resumo_conta_cada_extrato_uma_vez(projeto, capsys):
    assert cli.main(["resumo"]) == 0
    saida = capsys.readouterr().out

    # por diário: 6 de chá, 1 de obra e 1 com pessoa física, este igual nos dois diários
    assert "| Extratos únicos | 15 |" in saida
    assert "| Com termo de obra no objeto | 2 |" in saida
    assert "| Parecem ser com pessoa física | 1 |" in saida
    assert "| Tipo `contrato` | 15 |" in saida
    assert "| `cnpj` | 15 |" in saida


def test_amostra_pula_os_dias_pedidos_e_vira_pagina(projeto, tmp_path, capsys):
    periodo = ["--desde", "2026-01-01", "--ate", "2026-01-31", "--fora", "2026-01-02"]
    assert cli.main(["amostrar", *periodo, "--quantidade", "3", "--de-obra", "1"]) == 0
    amostra = ler_casos(tmp_path / "avaliacao" / "amostra.jsonl")
    assert len(amostra) == 3
    assert all(c.id.startswith("cwb-2026-01-01") for c in amostra)

    assert cli.main(["conferencia"]) == 0
    assert "4 casos para conferir" in capsys.readouterr().out
    html = (tmp_path / "avaliacao" / "conferencia.html").read_text("utf-8")
    assert "__DADOS__" not in html
    assert all(c.id in html for c in amostra)


def test_texto_do_diario_nao_fecha_o_script_da_pagina():
    malicioso = Caso("c1", "http://x", "Objeto: </script><script>alert(1)</script>", "", {})

    assert pagina([malicioso]).count("</script>") == 1


def test_gabarito_do_repositorio_usa_so_campos_que_existem():
    for item in ler_casos(cli.GABARITO):
        assert set(item.esperado) <= set(CAMPOS)
