"""Monitoreo de punta a punta: el sitio de un cliente cambia entre dos chequeos."""

import shutil
from functools import partial
from http.server import ThreadingHTTPServer
from threading import Thread

import pytest
from conftest import FIXTURES, _SinRegistro  # pythonpath = tests

from chequeo_web import db
from chequeo_web.cli import main


@pytest.fixture
def sitio_cliente(tmp_path):
    """Copia editable del sitio bueno, servida en su propio puerto."""
    raiz = tmp_path / "sitio"
    shutil.copytree(FIXTURES / "sitio_bueno", raiz)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(_SinRegistro, directory=str(raiz)))
    Thread(target=httpd.serve_forever, daemon=True).start()
    yield raiz, f"http://127.0.0.1:{httpd.server_address[1]}/index.html"
    httpd.shutdown()


def _correr(*args: str) -> int:
    with pytest.raises(SystemExit) as salida:
        main(list(args))
    return salida.value.code


def test_monitorear_detecta_que_el_cliente_rompio_su_whatsapp(sitio_cliente, tmp_path, capsys):
    raiz, url = sitio_cliente
    clientes = tmp_path / "clientes.csv"
    clientes.write_text(f"url,negocio\n{url},Panadería Sol\n", encoding="utf-8")
    base = tmp_path / "chequeo.db"
    comunes = ["--sin-navegador", "--db", str(base), "--salida", str(tmp_path / "reportes")]

    assert _correr("monitorear", str(clientes), *comunes) == 0  # primer chequeo: sin alertas

    # El cliente edita su web y borra el código de país del enlace de WhatsApp.
    index = raiz / "index.html"
    index.write_text(
        index.read_text("utf-8").replace("wa.me/51987654321", "wa.me/987654321"), "utf-8"
    )
    alertas = tmp_path / "alertas.txt"
    assert _correr("monitorear", str(clientes), *comunes, "--alertas", str(alertas)) == 2

    salida = capsys.readouterr().out
    assert "ALERTAS (1)" in salida
    assert "código de Perú" in alertas.read_text("utf-8")

    reportes = sorted((tmp_path / "reportes").glob("*.html"))
    html = reportes[-1].read_text("utf-8")
    assert "Desde el chequeo anterior" in html
    assert "Problemas nuevos" in html

    conexion = db.conectar(base)
    assert len(db.historial(conexion)) == 2
    conexion.close()


def test_monitorear_avisa_si_el_sitio_se_cae(tmp_path, capsys):
    clientes = tmp_path / "clientes.csv"
    clientes.write_text("url,negocio\nhttp://127.0.0.1:9/,Sitio caído\n", encoding="utf-8")
    codigo = _correr("monitorear", str(clientes), "--sin-navegador", "--db",
                     str(tmp_path / "c.db"), "--salida", str(tmp_path))  # fmt: skip
    assert codigo == 2
    assert "Sitio caído: la página no abre" in capsys.readouterr().out
