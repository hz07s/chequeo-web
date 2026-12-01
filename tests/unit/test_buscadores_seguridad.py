import pytest

from chequeo_web.modelos import Estado
from chequeo_web.pagina import Pagina
from chequeo_web.revisiones import revisar_buscadores, revisar_seguridad


def _buscadores(html: str) -> dict:
    return {h.codigo: h for h in revisar_buscadores(Pagina.desde_html(html))}


# Valores límite del título: 10 y 65 caracteres son válidos; 9 y 66 no.
@pytest.mark.parametrize(
    "largo, estado",
    [
        (0, Estado.FALLA),
        (9, Estado.AVISO),
        (10, Estado.OK),
        (65, Estado.OK),
        (66, Estado.AVISO),
    ],
)
def test_largo_del_titulo(largo, estado):
    html = f"<title>{'a' * largo}</title>" if largo else "<p>sin título</p>"
    assert _buscadores(html)["titulo"].estado is estado


@pytest.mark.parametrize(
    "largo, estado",
    [(49, Estado.AVISO), (50, Estado.OK), (160, Estado.OK), (161, Estado.AVISO)],
)
def test_largo_de_la_descripcion(largo, estado):
    html = f'<meta name="description" content="{"d" * largo}">'
    assert _buscadores(html)["descripcion"].estado is estado


@pytest.mark.parametrize(
    "metas, estado, puntos",
    [
        ('<meta property="og:title" content="T"><meta property="og:image" content="i.jpg">',
         Estado.OK, 4),
        ('<meta property="og:title" content="T">', Estado.AVISO, 2),
        ("", Estado.FALLA, 0),
    ],
)  # fmt: skip
def test_vista_previa_al_compartir(metas, estado, puntos):
    h = _buscadores(metas)["vista_previa"]
    assert (h.estado, h.puntos) == (estado, puntos)


@pytest.mark.parametrize(
    "imgs, estado",
    [
        (
            '<img alt="a"><img alt="b"><img alt="c"><img alt="d"><img>',
            Estado.OK,
        ),  # 20 %
        ('<img alt="a"><img alt="b"><img><img>', Estado.AVISO),  # 50 %
        ("", Estado.OMITIDO),
    ],
)
def test_texto_alternativo_de_imagenes(imgs, estado):
    assert _buscadores(imgs)["imagenes_alt"].estado is estado


def _pagina(url: str, certificado=True, redirige=True) -> Pagina:
    p = Pagina(url, url, 200, "<p></p>", 0.1, certificado, redirige)
    return p


@pytest.mark.parametrize(
    "pagina, https, redireccion",
    [
        (_pagina("https://a.pe/"), Estado.OK, Estado.OK),
        (_pagina("https://a.pe/", redirige=False), Estado.OK, Estado.FALLA),
        (_pagina("https://a.pe/", certificado=False), Estado.FALLA, Estado.OK),
        (_pagina("http://a.pe/", redirige=False), Estado.FALLA, Estado.FALLA),
        (_pagina("https://a.pe/", redirige=None), Estado.OK, Estado.OMITIDO),
    ],
)
def test_seguridad(pagina, https, redireccion):
    h = {x.codigo: x for x in revisar_seguridad(pagina)}
    assert (h["https"].estado, h["redireccion_https"].estado) == (https, redireccion)
