"""Download contra um servidor nesta máquina: nenhum teste sai para a internet."""

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.error import HTTPError

import conferir_fonte
import pytest


@pytest.fixture
def servidor(tmp_path, monkeypatch):
    """Redireciona /api para /final, que falha `falhas` vezes antes de responder."""

    class Pagina(BaseHTTPRequestHandler):
        falhas = 0
        acessos = 0

        def do_GET(self):
            if self.path == "/api":
                self.send_response(302)
                self.send_header("Location", "/final")
                self.end_headers()
                return
            Pagina.acessos += 1
            self.send_response(500 if Pagina.acessos <= Pagina.falhas else 200)
            self.end_headers()
            self.wfile.write(b"diario")

        def log_message(self, *args):
            pass

    monkeypatch.setattr(conferir_fonte, "CACHE", tmp_path)
    monkeypatch.setattr(conferir_fonte.time, "sleep", lambda segundos: None)
    http = HTTPServer(("127.0.0.1", 0), Pagina)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield Pagina, f"http://127.0.0.1:{http.server_port}/api"
    http.shutdown()
    http.server_close()


def test_insiste_ate_a_ultima_tentativa_mesmo_com_redirecionamento(servidor):
    """O urllib conta redirecionamentos dentro do pedido. Com o mesmo pedido em todas as
    tentativas, a quinta era recusada como laço infinito e escondia o erro verdadeiro."""
    pagina, url = servidor
    pagina.falhas = conferir_fonte.TENTATIVAS - 1

    assert conferir_fonte.baixar(url) == b"diario"


def test_desiste_mostrando_o_erro_do_servidor(servidor):
    pagina, url = servidor
    pagina.falhas = conferir_fonte.TENTATIVAS

    with pytest.raises(HTTPError) as erro:
        conferir_fonte.baixar(url)
    assert erro.value.code == 500


def test_segunda_leitura_vem_do_disco(servidor):
    pagina, url = servidor
    conferir_fonte.baixar(url)
    conferir_fonte.baixar(url)

    assert pagina.acessos == 1
