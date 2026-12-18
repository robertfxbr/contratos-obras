import json
import shutil
from pathlib import Path

import pytest

from contratos_obras import cli
from contratos_obras.classificacao.conferir import Conferido, aplicar, ler_conferidos, resumo
from contratos_obras.classificacao.rotulos import ler_planilha

AVALIACAO = Path(__file__).parents[1] / "avaliacao"


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    planilha = tmp_path / "rotulos.csv"
    planilha.write_text(
        "n;categoria;objeto;observacao\n"
        "1;nao_obra;Serviço </script> de copa;\n"
        "2;obra_nova;Quadra na praça; é reforma?\n"
        "3;nao_obra;Compra de atum;\n",
        encoding="utf-8-sig",
    )
    amostra = [
        {"n": n, "digest": str(n), "data": data, "objeto": objeto, "grupo": n, "faixa": "resto"}
        | {"peso": 1.0}
        for n, data, objeto in [
            (1, "2026-01-05", "Serviço </script> de copa"),
            (2, "2026-01-05", "Quadra na praça"),
            (3, "2026-09-01", "Compra de atum"),
        ]
    ]
    (tmp_path / "amostra.jsonl").write_text("\n".join(map(json.dumps, amostra)), encoding="utf-8")
    monkeypatch.setattr(cli, "ROTULOS", planilha)
    monkeypatch.setattr(cli, "AMOSTRA_DE_ROTULOS", tmp_path / "amostra.jsonl")
    monkeypatch.setattr(cli, "ROTULOS_CONFERIDOS", tmp_path / "conferidos.jsonl")
    monkeypatch.setattr(cli, "PAGINA_DE_ROTULOS", tmp_path / "pagina.html")
    return tmp_path


def responder(pasta: Path, *respostas: tuple[int, str, str]) -> Path:
    arquivo = pasta / "baixado.jsonl"
    linhas = [json.dumps({"n": n, "primeira": p, "final": f}) for n, p, f in respostas]
    arquivo.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return arquivo


def test_pagina_traz_duvida_primeiro_e_depois_o_teste(pasta):
    assert cli.main(["pagina-de-rotulos"]) == 0

    html = (pasta / "pagina.html").read_text(encoding="utf-8")
    dados = html.split("categorias } = ", 1)[1]
    casos = json.JSONDecoder().raw_decode(dados)[0]["casos"]
    assert [caso["n"] for caso in casos] == [2, 3, 1]
    assert html.count("</script>") == 1


def test_aplicar_troca_o_rotulo_e_guarda_o_original(pasta, capsys):
    arquivo = responder(pasta, (1, "nao_obra", "nao_obra"), (2, "nao_obra", "reforma_manutencao"))
    assert cli.main(["aplicar-conferencia", str(arquivo)]) == 0

    assert [linha["categoria"] for linha in ler_planilha(cli.ROTULOS)] == [
        "nao_obra",
        "reforma_manutencao",
        "nao_obra",
    ]
    saida = capsys.readouterr().out
    assert "conferiu 2 dos 3" in saida
    assert "primeira resposta: 1 de 2" in saida
    assert "trocados depois da conferência: 1" in saida

    # de novo, com mais um caso: o rótulo original continua o primeiro
    arquivo = responder(pasta, (2, "nao_obra", "nao_obra"), (3, "nao_obra", "nao_obra"))
    aplicar(arquivo, cli.ROTULOS, cli.ROTULOS_CONFERIDOS)
    conferidos = ler_conferidos(cli.ROTULOS_CONFERIDOS)
    assert [c.n for c in conferidos] == [1, 2, 3]
    assert conferidos[1] == Conferido(2, "obra_nova", "nao_obra", "nao_obra")


def test_aplicar_recusa_resposta_estranha_sem_mexer_na_planilha(pasta):
    antes = cli.ROTULOS.read_bytes()
    with pytest.raises(ValueError, match="não é desta amostra"):
        aplicar(responder(pasta, (99, "nao_obra", "nao_obra")), cli.ROTULOS, pasta / "c.jsonl")
    assert cli.ROTULOS.read_bytes() == antes


def test_planilha_publicada_sai_igual_quando_nada_muda(tmp_path):
    copia = tmp_path / "rotulos.csv"
    shutil.copy(AVALIACAO / "rotulos.csv", copia)
    primeira = ler_planilha(copia)[0]
    resposta = (int(primeira["n"]), primeira["categoria"], primeira["categoria"])
    aplicar(responder(tmp_path, resposta), copia, tmp_path / "c.jsonl")
    assert ler_planilha(copia) == ler_planilha(AVALIACAO / "rotulos.csv")


def test_resumo_sem_conferencia_diz_que_nao_houve():
    assert "sem conferência humana" in resumo([], 282)[0]
    assert len(resumo([Conferido(1, "nao_obra", "nao_obra", "nao_obra")], 282)) == 5
