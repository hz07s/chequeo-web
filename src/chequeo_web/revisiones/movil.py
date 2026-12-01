"""¿Se ve bien en el celular? La mayoría de visitas a un negocio local llegan desde ahí."""

from __future__ import annotations

from chequeo_web.modelos import Categoria, Estado, Hallazgo
from chequeo_web.navegador import DatosNavegador
from chequeo_web.pagina import Pagina

C = Categoria.MOVIL
TOLERANCIA_PX = 5


def _revisar_viewport(p: Pagina) -> Hallazgo:
    etiqueta = p.soup.find("meta", attrs={"name": "viewport"})
    contenido = (etiqueta.get("content") or "") if etiqueta else ""
    if "width=device-width" in contenido.replace(" ", ""):
        return Hallazgo(
            "viewport",
            C,
            Estado.OK,
            8,
            8,
            "La página está preparada para pantallas de celular",
        )
    return Hallazgo(
        "viewport", C, Estado.FALLA, 0, 8,
        "La página no está preparada para celulares",
        "En el celular se ve como una versión de computadora en miniatura: hay que hacer "
        "zoom para leer.",
        "Agrega la etiqueta viewport (width=device-width) y un diseño adaptable.",
    )  # fmt: skip


def _revisar_desborde(d: DatosNavegador | None) -> Hallazgo:
    if d is None:
        return Hallazgo(
            "desborde_lateral",
            C,
            Estado.OMITIDO,
            0,
            8,
            "No se revisó el desplazamiento lateral",
        )
    if d.ancho_contenido <= d.ancho_ventana + TOLERANCIA_PX:
        return Hallazgo(
            "desborde_lateral", C, Estado.OK, 8, 8,
            "En el celular no hay que mover la página de lado",
        )  # fmt: skip
    return Hallazgo(
        "desborde_lateral", C, Estado.FALLA, 0, 8,
        "En el celular la página se sale de la pantalla por los costados",
        f"El contenido mide {d.ancho_contenido} px en una pantalla de {d.ancho_ventana} px: "
        "el cliente tiene que arrastrar de lado para ver todo.",
        "Revisa las imágenes, tablas o bloques con ancho fijo y hazlos adaptables.",
    )  # fmt: skip


def _revisar_texto(d: DatosNavegador | None) -> Hallazgo:
    if d is None or d.textos == 0:
        return Hallazgo(
            "texto_legible", C, Estado.OMITIDO, 0, 4, "No se revisó el tamaño del texto"
        )
    fraccion = d.textos_pequenos / d.textos
    if fraccion <= 0.1:
        return Hallazgo("texto_legible", C, Estado.OK, 4, 4, "El texto se lee bien en el celular")
    leve = fraccion <= 0.4
    return Hallazgo(
        "texto_legible", C, Estado.AVISO if leve else Estado.FALLA, 2 if leve else 0, 4,
        f"El {fraccion:.0%} del texto es demasiado pequeño para leerlo en el celular",
        "Debajo de 12 px el texto cansa la vista, sobre todo a clientes mayores.",
        "Usa al menos 16 px para el texto normal.",
    )  # fmt: skip


def revisar_movil(p: Pagina, d: DatosNavegador | None) -> list[Hallazgo]:
    return [_revisar_viewport(p), _revisar_desborde(d), _revisar_texto(d)]
