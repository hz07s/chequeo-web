"""Celular, velocidad, enlaces, puntaje y utilidades (sin red ni navegador)."""

import json

import pytest

from chequeo_web.modelos import Categoria, Estado, Hallazgo, nivel, puntaje
from chequeo_web.navegador import DatosNavegador, analizar_red
from chequeo_web.pagina import Pagina, normalizar_url
from chequeo_web.reporte import slug
from chequeo_web.revisiones import revisar_enlaces, revisar_movil, revisar_velocidad
from chequeo_web.revisiones.enlaces import clasificar, extraer_enlaces, puntos_por_rotos

MB = 1024 * 1024


def datos(**cambios) -> DatosNavegador:
    base = dict(ancho_ventana=390, ancho_contenido=390, textos=10, textos_pequenos=0,
                segundos_carga=1.0, bytes_transferidos=1 * MB)  # fmt: skip
    return DatosNavegador(**{**base, **cambios})


def _por_codigo(hallazgos):
    return {h.codigo: h for h in hallazgos}


# --- Celular -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "contenido, estado",
    [("width=device-width, initial-scale=1", Estado.OK), ("width = device-width", Estado.OK),
     ("width=980", Estado.FALLA), (None, Estado.FALLA)],
)  # fmt: skip
def test_viewport(contenido, estado):
    html = f'<meta name="viewport" content="{contenido}">' if contenido else ""
    assert _por_codigo(revisar_movil(Pagina.desde_html(html), None))["viewport"].estado is estado


@pytest.mark.parametrize(
    "ancho, estado",
    [(390, Estado.OK), (395, Estado.OK), (396, Estado.FALLA), (1200, Estado.FALLA)],
)
def test_desborde_lateral_con_tolerancia_de_5px(ancho, estado):
    h = _por_codigo(revisar_movil(Pagina.desde_html(""), datos(ancho_contenido=ancho)))
    assert h["desborde_lateral"].estado is estado


@pytest.mark.parametrize(
    "pequenos, estado",
    [(1, Estado.OK), (2, Estado.AVISO), (4, Estado.AVISO), (5, Estado.FALLA)],
)
def test_texto_pequeno_sobre_10_elementos(pequenos, estado):
    h = _por_codigo(revisar_movil(Pagina.desde_html(""), datos(textos_pequenos=pequenos)))
    assert h["texto_legible"].estado is estado


def test_sin_navegador_las_medidas_quedan_omitidas():
    h = _por_codigo([*revisar_movil(Pagina.desde_html(""), None), *revisar_velocidad(None)])
    for codigo in ("desborde_lateral", "texto_legible", "tiempo_carga", "peso"):
        assert h[codigo].estado is Estado.OMITIDO


# --- Velocidad -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "segundos, estado",
    [(3.0, Estado.OK), (3.01, Estado.AVISO), (6.0, Estado.AVISO), (6.01, Estado.FALLA)],
)
def test_tiempo_de_carga(segundos, estado):
    assert (
        _por_codigo(revisar_velocidad(datos(segundos_carga=segundos)))["tiempo_carga"].estado
        is estado
    )


@pytest.mark.parametrize(
    "mb, estado",
    [(3.0, Estado.OK), (3.1, Estado.AVISO), (6.0, Estado.AVISO), (6.1, Estado.FALLA)],
)
def test_peso(mb, estado):
    h = _por_codigo(revisar_velocidad(datos(bytes_transferidos=int(mb * MB))))
    assert h["peso"].estado is estado


def _evento(metodo, **params):
    return {"message": json.dumps({"message": {"method": metodo, "params": params}})}


def _respuesta(rid, url):
    return _evento("Network.responseReceived", requestId=rid, response={"url": url})


def test_analiza_el_registro_de_red():
    registro = [
        _respuesta("1", "https://n.pe/"),
        _evento("Network.loadingFinished", requestId="1", encodedDataLength=1000),
        _evento("Network.requestWillBeSent", requestId="2"),
        _respuesta("2", "https://n.pe/portada.png"),
        _evento("Network.loadingFinished", requestId="2", encodedDataLength=5000),
        _evento("Network.loadingFinished", requestId="3", encodedDataLength=500),
        {"message": "no es json"},
    ]
    total, pesados = analizar_red(registro, top=2)
    assert total == 6500
    assert pesados == [("https://n.pe/portada.png", 5000), ("https://n.pe/", 1000)]


def test_el_hallazgo_de_peso_nombra_los_archivos_grandes():
    pesados = (("https://n.pe/img/portada.png", 14 * MB), ("https://n.pe/a.css", 1000))
    d = datos(bytes_transferidos=20 * MB, mas_pesados=pesados)
    h = _por_codigo(revisar_velocidad(d))["peso"]
    assert h.estado is Estado.FALLA
    assert "portada.png (14.0 MB)" in h.detalle
    assert "a.css" not in h.detalle  # lo chico no se menciona


# --- Enlaces -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "codigo, esperado",
    [(200, "ok"), (301, "ok"), (399, "ok"), (400, "roto"), (404, "roto"), (500, "roto"),
     (None, "roto"), (403, "no_verificable"), (429, "no_verificable"), (999, "no_verificable")],
)  # fmt: skip
def test_clasifica_codigos_http(codigo, esperado):
    assert clasificar(codigo) == esperado


@pytest.mark.parametrize("rotos, puntos", [(0, 10), (1, 6), (2, 3), (3, 3), (4, 0)])
def test_puntos_por_enlaces_rotos(rotos, puntos):
    assert puntos_por_rotos(rotos) == puntos


def test_extrae_enlaces_absolutos_sin_duplicados():
    p = Pagina.desde_html(
        '<a href="/a">A</a><a href="/a#seccion">A otra vez</a><a href="#arriba">x</a>'
        '<a href="mailto:a@b.pe">m</a><a href="tel:+51">t</a><a href="https://otro.pe">o</a>',
        url="https://negocio.pe/inicio/",
    )
    assert extraer_enlaces(p) == ["https://negocio.pe/a", "https://otro.pe"]


def test_enlaces_rotos_con_comprobador_simulado():
    p = Pagina.desde_html('<a href="/ok">1</a><a href="/roto">2</a><a href="https://ig.com">3</a>')
    respuestas = {"https://negocio.pe/ok": 200, "https://negocio.pe/roto": 404,
                  "https://ig.com": 999}  # fmt: skip
    (h,) = revisar_enlaces(p, comprobar=respuestas.get)
    assert (h.estado, h.puntos) == (Estado.AVISO, 6)
    assert "negocio.pe/roto" in h.detalle and "ig.com" not in h.detalle


# --- Puntaje y utilidades ------------------------------------------------------------------


def _h(estado, puntos, maximo):
    return Hallazgo("x", Categoria.CONTACTO, estado, puntos, maximo, "t")


def test_puntaje_ignora_lo_omitido():
    hs = [_h(Estado.OK, 10, 10), _h(Estado.FALLA, 0, 10), _h(Estado.OMITIDO, 0, 80)]
    assert puntaje(hs) == 50


def test_puntaje_sin_nada_medido():
    assert puntaje([_h(Estado.OMITIDO, 0, 5)]) is None


def test_hallazgo_rechaza_puntos_fuera_de_rango():
    with pytest.raises(ValueError):
        _h(Estado.OK, 11, 10)


@pytest.mark.parametrize(
    "valor, esperado",
    [(100, "Muy bien"), (85, "Muy bien"), (84, "Aceptable"), (65, "Aceptable"),
     (64, "Necesita mejoras"), (40, "Necesita mejoras"), (39, "Crítico"), (None, "Sin datos")],
)  # fmt: skip
def test_niveles(valor, esperado):
    assert nivel(valor) == esperado


@pytest.mark.parametrize(
    "entrada, esperado",
    [("negocio.pe", "https://negocio.pe/"), ("http://negocio.pe/menu", "http://negocio.pe/menu"),
     ("  https://www.negocio.com.pe  ", "https://www.negocio.com.pe/"),
     ("http://localhost:8000", "http://localhost:8000/")],
)  # fmt: skip
def test_normaliza_urls(entrada, esperado):
    assert normalizar_url(entrada) == esperado


@pytest.mark.parametrize("entrada", ["", "ftp://negocio.pe", "negocio", "https://"])
def test_rechaza_urls_invalidas(entrada):
    with pytest.raises(ValueError):
        normalizar_url(entrada)


def test_slug_para_nombres_de_archivo():
    assert slug("Panadería Sol & Hijos") == "panaderia-sol-hijos"
    assert slug("¡¡!!") == "sitio"


def test_urgentes_ordena_por_puntos_perdidos_y_luego_por_gravedad():
    from chequeo_web.modelos import Auditoria

    aviso = Hallazgo("carga", Categoria.VELOCIDAD, Estado.AVISO, 5, 10, "lento")
    falla = Hallazgo("peso", Categoria.VELOCIDAD, Estado.FALLA, 0, 5, "pesado")
    grave = Hallazgo("whatsapp", Categoria.CONTACTO, Estado.FALLA, 0, 15, "sin whatsapp")
    ok = Hallazgo("https", Categoria.SEGURIDAD, Estado.OK, 10, 10, "bien")
    a = Auditoria("u", "u", "n", [aviso, ok, falla, grave])
    assert [h.codigo for h in a.urgentes()] == ["whatsapp", "peso", "carga"]
