import pytest

from chequeo_web.modelos import Estado
from chequeo_web.pagina import Pagina
from chequeo_web.revisiones.contacto import (
    clasificar_numero,
    es_enlace_whatsapp,
    numero_whatsapp,
    revisar_contacto,
)


def _por_codigo(html: str) -> dict:
    return {h.codigo: h for h in revisar_contacto(Pagina.desde_html(html))}


@pytest.mark.parametrize(
    "href, esperado",
    [
        ("https://wa.me/51987654321", True),
        ("https://api.whatsapp.com/send?phone=51987654321", True),
        ("https://www.wa.me/51987654321", True),
        ("whatsapp://send?phone=51987654321", True),
        ("https://wa.link/abc123", True),
        ("https://facebook.com/negocio", False),
        ("https://notwa.me/51987654321", False),  # dominio parecido, no es WhatsApp
    ],
)
def test_reconoce_enlaces_de_whatsapp(href, esperado):
    assert es_enlace_whatsapp(href) is esperado


@pytest.mark.parametrize(
    "href, esperado",
    [
        ("https://wa.me/51987654321", "51987654321"),
        ("https://wa.me/+51 987-654-321", "51987654321"),
        ("https://api.whatsapp.com/send?phone=51987654321&text=Hola", "51987654321"),
        ("https://wa.link/abc123", None),
    ],
)
def test_extrae_el_numero(href, esperado):
    assert numero_whatsapp(href) == esperado


# Particiones de equivalencia y valores límite sobre la longitud y el prefijo del número.
@pytest.mark.parametrize(
    "digitos, esperado",
    [
        ("51987654321", "ok"),  # Perú, 11 dígitos, celular
        ("987654321", "sin_codigo"),  # celular sin el 51
        ("5198765432", "invalido"),  # 10 dígitos: falta uno
        ("519876543210", "invalido"),  # 12 dígitos: sobra uno
        ("51054123456", "invalido"),  # Perú pero no es celular
        ("12025550123", "ok"),  # otro país con código (EE. UU.)
        ("123456789", "invalido"),  # 9 dígitos que no empiezan en 9
        ("123", "invalido"),
        ("1234567890123456", "invalido"),  # 16 dígitos: más que el máximo internacional
    ],
)
def test_clasifica_numeros(digitos, esperado):
    assert clasificar_numero(digitos) == esperado


def test_sin_whatsapp_pierde_los_15_puntos():
    h = _por_codigo("<p>Hola</p>")
    assert h["whatsapp"].estado is Estado.FALLA
    assert (h["whatsapp"].puntos, h["whatsapp"].maximo) == (0, 15)
    assert "whatsapp_numero" not in h


def test_whatsapp_sin_codigo_de_pais():
    h = _por_codigo('<a href="https://wa.me/987654321">WhatsApp</a>')
    assert h["whatsapp"].estado is Estado.OK
    assert h["whatsapp_numero"].estado is Estado.FALLA
    assert "51" in h["whatsapp_numero"].titulo


def test_whatsapp_acortado_no_se_puede_revisar():
    h = _por_codigo('<a href="https://wa.link/xyz">WhatsApp</a>')
    assert h["whatsapp_numero"].estado is Estado.OMITIDO


@pytest.mark.parametrize(
    "html, estado",
    [
        ('<a href="tel:+51987654321">Llamar</a>', Estado.OK),
        ("<p>Llámanos al 987 654 321</p>", Estado.AVISO),
        ("<p>Teléfono: (054) 123456</p>", Estado.AVISO),
        ("<p>Atendemos de 8 a 19 h</p>", Estado.FALLA),
    ],
)
def test_telefono(html, estado):
    assert _por_codigo(html)["telefono"].estado is estado


@pytest.mark.parametrize(
    "html, estado",
    [
        ('<a href="https://maps.app.goo.gl/abc">Cómo llegar</a>', Estado.OK),
        ('<iframe src="https://www.google.com/maps/embed?pb=1"></iframe>', Estado.OK),
        ("<p>Av. Ejército 101, Yanahuara</p>", Estado.AVISO),
        ("<p>Solo delivery</p>", Estado.FALLA),
    ],
)
def test_ubicacion(html, estado):
    assert _por_codigo(html)["ubicacion"].estado is estado
