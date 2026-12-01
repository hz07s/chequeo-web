"""Auditorías completas contra sitios servidos en localhost (tests/fixtures)."""

from urllib.parse import urlparse

import pytest

from chequeo_web import db
from chequeo_web.auditoria import evaluar
from chequeo_web.modelos import Auditoria, Estado
from chequeo_web.navegador import medir
from chequeo_web.pagina import SitioInaccesible, descargar, nueva_sesion
from chequeo_web.reporte import guardar_reporte
from chequeo_web.revisiones.enlaces import comprobar_http


def _comprobador_local():
    """Comprueba de verdad los enlaces locales; los externos se dan por buenos (sin internet)."""
    sesion = nueva_sesion()

    def comprobar(url: str) -> int | None:
        if urlparse(url).hostname == "127.0.0.1":
            return comprobar_http(url, sesion)
        return 200

    return comprobar


def _auditar_sin_navegador(url: str) -> Auditoria:
    p = descargar(url)
    return Auditoria(p.url_pedida, p.url_final, "prueba", evaluar(p, None, _comprobador_local()),
                     con_navegador=False)  # fmt: skip


def _estados(a: Auditoria) -> dict[str, Estado]:
    return {h.codigo: h.estado for h in a.hallazgos}


def test_sitio_bueno_solo_falla_en_https(servidor):
    a = _auditar_sin_navegador(f"{servidor}/sitio_bueno/index.html")
    problemas = {c for c, e in _estados(a).items() if e in (Estado.FALLA, Estado.AVISO)}
    # Es lo único que un servidor local sin certificado no puede cumplir.
    assert problemas == {"https", "redireccion_https"}


def test_sitio_malo_detecta_los_defectos_sembrados(servidor):
    e = _estados(_auditar_sin_navegador(f"{servidor}/sitio_malo/index.html"))
    assert e["viewport"] is Estado.FALLA
    assert e["whatsapp_numero"] is Estado.FALLA
    assert e["telefono"] is Estado.AVISO
    assert e["ubicacion"] is Estado.AVISO
    assert e["descripcion"] is Estado.FALLA
    assert e["vista_previa"] is Estado.FALLA
    assert e["imagenes_alt"] is Estado.AVISO
    assert e["encabezado"] is Estado.AVISO
    assert e["enlaces_rotos"] is Estado.AVISO  # promociones.html no existe


def test_el_sitio_bueno_puntua_mas_que_el_malo(servidor):
    bueno = _auditar_sin_navegador(f"{servidor}/sitio_bueno/index.html")
    malo = _auditar_sin_navegador(f"{servidor}/sitio_malo/index.html")
    assert bueno.puntaje > malo.puntaje + 30


def test_pagina_inexistente_es_inaccesible(servidor):
    with pytest.raises(SitioInaccesible, match="404"):
        descargar(f"{servidor}/no-existe.html")


def test_guarda_y_exporta_a_sqlite(servidor, tmp_path):
    a = _auditar_sin_navegador(f"{servidor}/sitio_malo/index.html")
    conexion = db.conectar(tmp_path / "chequeo.db")
    db.guardar(conexion, a, rubro="ferretería", distrito="Cercado")
    db.guardar_error(conexion, "2026-12-01T10:00:00", "https://caido.pe/", "timeout")
    assert len(db.historial(conexion)) == 2
    frecuentes = conexion.execute(
        "SELECT pct_con_problema FROM v_problemas_frecuentes WHERE codigo = 'viewport'"
    ).fetchone()
    assert frecuentes == (100.0,)
    archivos = db.exportar(conexion, tmp_path / "csv")
    assert {f.name for f in archivos} == {"auditoria.csv", "hallazgo.csv",
                                          "v_problemas_frecuentes.csv"}  # fmt: skip
    conexion.close()


def test_reporte_html_sin_navegador(servidor, tmp_path):
    a = _auditar_sin_navegador(f"{servidor}/sitio_malo/index.html")
    html = guardar_reporte(a, tmp_path, contacto="WhatsApp de prueba", pdf=False).read_text("utf-8")
    assert "Lo más urgente" in html
    assert "WhatsApp de prueba" in html
    assert "no cuentan en el puntaje" in html


# --- Con Chrome real -----------------------------------------------------------------------


@pytest.mark.navegador
def test_chrome_detecta_texto_pequeno(servidor):
    d = medir(f"{servidor}/sitio_malo/index.html")
    assert d.textos_pequenos / d.textos > 0.4
    assert d.bytes_transferidos > 0
    assert d.captura_movil.startswith(b"\x89PNG")


@pytest.mark.navegador
def test_sin_viewport_chrome_disena_a_980px(servidor):
    # Sin <meta viewport>, Chrome móvil diseña la página a 980 px y la muestra en miniatura.
    # Se mide el ancho de diseño (clientWidth) y no innerWidth, porque Chrome además aleja el
    # zoom para que quepa todo y eso escondería el desborde (ver docs/decisiones.md).
    d = medir(f"{servidor}/sitio_malo/index.html")
    assert d.ancho_ventana == 980
    assert d.ancho_contenido == 1200


@pytest.mark.navegador
def test_chrome_detecta_desborde_lateral(servidor):
    d = medir(f"{servidor}/sitio_desborde/index.html")
    assert d.ancho_ventana == 390
    assert d.ancho_contenido >= 900


@pytest.mark.navegador
def test_chrome_sitio_bueno_cabe_en_el_celular(servidor):
    d = medir(f"{servidor}/sitio_bueno/index.html")
    assert d.ancho_contenido <= d.ancho_ventana + 5
    assert d.textos_pequenos == 0


@pytest.mark.navegador
def test_genera_el_pdf(servidor, tmp_path):
    p = descargar(f"{servidor}/sitio_malo/index.html")
    d = medir(p.url_final)
    a = Auditoria(p.url_pedida, p.url_final, "Ferretería El Clavo",
                  evaluar(p, d, _comprobador_local()), captura_movil=d.captura_movil,
                  captura_escritorio=d.captura_escritorio)  # fmt: skip
    pdf = guardar_reporte(a, tmp_path)
    assert pdf.suffix == ".pdf"
    assert pdf.read_bytes().startswith(b"%PDF")
