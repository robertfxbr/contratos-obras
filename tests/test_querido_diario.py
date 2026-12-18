"""Coleta contra um servidor nesta máquina: nenhum teste sai para a internet."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import pytest

from contratos_obras import cli
from contratos_obras.coleta import querido_diario as qd

TOTAL = 5


class Servidor(BaseHTTPRequestHandler):
    """Imita a API: /api redireciona para /lista, e cada diário fica em /texto/N."""

    falhas: dict[str, list[int]]
    acessos: list[str]

    def do_GET(self):
        url = urlsplit(self.path)
        self.acessos.append(url.path)
        if self.falhas.get(url.path):
            self.send_error(self.falhas[url.path].pop(0))
        elif url.path == "/api":
            self.send_response(302)
            self.send_header("Location", f"/lista?{url.query}")
            self.end_headers()
        elif url.path == "/lista":
            self.responder(json.dumps(self.pagina(parse_qs(url.query))).encode())
        else:
            self.responder(f"texto de {url.path}".encode())

    def pagina(self, consulta):
        inicio, tamanho = int(consulta["offset"][0]), int(consulta["size"][0])
        base = f"http://{self.headers['Host']}"
        itens = [
            {"date": f"2026-01-0{n}", "url": f"{base}/pdf/{n}", "txt_url": f"{base}/texto/{n}"}
            for n in range(1, TOTAL + 1)
        ]
        return {"total_gazettes": TOTAL, "gazettes": itens[inicio : inicio + tamanho]}

    def responder(self, corpo):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *args):
        pass


@pytest.fixture
def api(monkeypatch):
    Servidor.falhas, Servidor.acessos = {}, []
    http = ThreadingHTTPServer(("127.0.0.1", 0), Servidor)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    endereco = f"http://127.0.0.1:{http.server_port}"
    monkeypatch.setattr(qd, "BASE", f"{endereco}/api")
    monkeypatch.setattr(qd, "POR_PAGINA", 2)
    monkeypatch.setattr(qd.time, "sleep", lambda segundos: None)
    yield endereco
    http.shutdown()
    http.server_close()


def coletar(pasta) -> int:
    periodo = ["--desde", "2026-01-01", "--ate", "2026-01-31"]
    return cli.main(["--dados", str(pasta), "coletar", *periodo])


def test_url_codificada_mantem_as_aspas_da_expressao():
    url = qd.montar_url(desde="2026-01-01", ate="2026-12-15", tamanho=30, deslocamento=60)
    consulta = parse_qs(urlsplit(url).query)

    assert " " not in url and '"' not in url
    assert consulta["querystring"] == ['"extrato de contrato"']
    assert consulta["territory_ids"] == ["4106902"]
    assert (consulta["size"], consulta["offset"]) == (["30"], ["60"])


def test_lista_passa_por_todas_as_paginas(api):
    assert [d.data for d in qd.listar("2026-01-01", "2026-01-31")] == [
        f"2026-01-0{n}" for n in range(1, TOTAL + 1)
    ]


def test_insiste_ate_a_ultima_tentativa_mesmo_com_redirecionamento(api):
    """O urllib conta redirecionamentos dentro do pedido. Com o mesmo pedido em todas as
    tentativas, a última era recusada como laço infinito e escondia o erro verdadeiro."""
    Servidor.falhas["/lista"] = [503] * (qd.TENTATIVAS - 1)

    assert len(qd.listar("2026-01-01", "2026-01-31")) == TOTAL


def test_desiste_mostrando_o_erro_do_servidor(api):
    Servidor.falhas["/texto/1"] = [503] * qd.TENTATIVAS

    with pytest.raises(HTTPError) as erro:
        qd.baixar(f"{api}/texto/1")
    assert erro.value.code == 503


def test_pedido_errado_nao_e_repetido_mas_excesso_de_pedidos_e(api):
    Servidor.falhas["/texto/1"] = [404]
    with pytest.raises(HTTPError):
        qd.baixar(f"{api}/texto/1")
    assert Servidor.acessos.count("/texto/1") == 1

    Servidor.falhas["/texto/2"] = [429]
    assert qd.baixar(f"{api}/texto/2") == b"texto de /texto/2"


def test_segunda_coleta_nao_baixa_de_novo(api, tmp_path):
    assert coletar(tmp_path) == 0
    assert len(list((tmp_path / "textos").glob("*.txt"))) == TOTAL
    Servidor.acessos.clear()

    assert coletar(tmp_path) == 0
    assert not [a for a in Servidor.acessos if a.startswith("/texto")]


def test_um_diario_com_falha_nao_derruba_os_outros(api, tmp_path, capsys):
    Servidor.falhas["/texto/3"] = [503] * qd.TENTATIVAS

    assert coletar(tmp_path) == 1
    assert "falhou: 2026-01-03" in capsys.readouterr().err
    assert len(list((tmp_path / "textos").glob("*.txt"))) == TOTAL - 1

    assert coletar(tmp_path) == 0  # rodar de novo completa o que faltou


def test_api_fora_do_ar_vira_mensagem(api, tmp_path, capsys):
    Servidor.falhas["/lista"] = [503] * qd.TENTATIVAS

    assert coletar(tmp_path) == 1
    assert "não respondeu" in capsys.readouterr().err
    assert not (tmp_path / "diarios.json").exists()


def test_lista_salva_volta_igual(tmp_path):
    diarios = [qd.Diario("2026-01-01", "http://x/pdf", "http://x/txt")]
    qd.salvar_lista(diarios, tmp_path / "nova" / "diarios.json")

    assert qd.ler_lista(tmp_path / "nova" / "diarios.json") == diarios
