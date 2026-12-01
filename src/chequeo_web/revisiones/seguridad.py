"""¿La página tiene candado (HTTPS) y obliga a usarlo?"""

from chequeo_web.modelos import Categoria, Estado, Hallazgo
from chequeo_web.pagina import Pagina

C = Categoria.SEGURIDAD
POR_QUE_HTTPS = (
    "Sin el candado, Chrome muestra «No seguro» junto a tu dirección y muchos clientes "
    "desconfían antes de leer nada. Google también posiciona peor a estos sitios."
)


def _revisar_https(p: Pagina) -> Hallazgo:
    if not p.usa_https:
        return Hallazgo(
            "https", C, Estado.FALLA, 0, 10,
            "Tu página no tiene candado de seguridad (HTTPS)",
            POR_QUE_HTTPS,
            "Activa un certificado SSL. La mayoría de hostings lo dan gratis (Let's Encrypt).",
        )  # fmt: skip
    if not p.certificado_valido:
        return Hallazgo(
            "https", C, Estado.FALLA, 0, 10,
            "El candado de seguridad está vencido o mal instalado",
            "Los navegadores muestran una pantalla roja de advertencia y casi nadie la pasa.",
            "Renueva o reinstala el certificado SSL en tu hosting.",
        )  # fmt: skip
    return Hallazgo("https", C, Estado.OK, 10, 10, "Tu página tiene candado de seguridad")


def _revisar_redireccion(p: Pagina) -> Hallazgo:
    if p.redirige_a_https is None:
        return Hallazgo(
            "redireccion_https", C, Estado.OMITIDO, 0, 5,
            "No pudimos comprobar la versión sin candado de tu dirección",
        )  # fmt: skip
    if p.redirige_a_https:
        return Hallazgo(
            "redireccion_https", C, Estado.OK, 5, 5,
            "Quien escribe tu dirección sin «https» llega igual a la versión segura",
        )  # fmt: skip
    return Hallazgo(
        "redireccion_https", C, Estado.FALLA, 0, 5,
        "Quien escribe tu dirección sin «https» entra a la versión no segura",
        "Es lo que pasa cuando alguien teclea tu web de memoria o la copia de un afiche.",
        "Configura en tu hosting la redirección automática de http a https.",
    )  # fmt: skip


def revisar_seguridad(p: Pagina) -> list[Hallazgo]:
    return [_revisar_https(p), _revisar_redireccion(p)]
