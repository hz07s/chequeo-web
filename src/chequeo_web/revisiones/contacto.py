"""¿Puede un cliente escribirte, llamarte y encontrarte desde la página?"""

import re
from urllib.parse import parse_qs, urlparse

from chequeo_web.modelos import Categoria, Estado, Hallazgo
from chequeo_web.pagina import Pagina

C = Categoria.CONTACTO
DOMINIOS_WHATSAPP = (
    "wa.me",
    "api.whatsapp.com",
    "web.whatsapp.com",
    "wa.link",
    "whatsapp.com",
)
DOMINIOS_MAPAS = (
    "maps.google.",
    "google.com/maps",
    "goo.gl/maps",
    "maps.app.goo.gl",
    "waze.com",
)
# Celular peruano (9 dígitos que empiezan en 9) o fijo con código de ciudad, p. ej. (054) 123456.
TELEFONO_EN_TEXTO = re.compile(
    r"(?:\+?51[\s-]?)?\b9\d{2}[\s-]?\d{3}[\s-]?\d{3}\b|\(0?\d{2}\)[\s-]?\d{3}[\s-]?\d{3,4}\b"
)
PALABRAS_DIRECCION = re.compile(
    r"\b(av\.|avenida|calle|jr\.|jir[oó]n|urb\.|mz\.|psje\.|pasaje|direcci[oó]n)", re.I
)


def _hrefs(p: Pagina) -> list[str]:
    return [(a.get("href") or "").strip() for a in p.soup.find_all("a")]


def es_enlace_whatsapp(href: str) -> bool:
    if href.startswith("whatsapp://"):
        return True
    host = (urlparse(href).hostname or "").removeprefix("www.")
    return host in DOMINIOS_WHATSAPP


def numero_whatsapp(href: str) -> str | None:
    """Dígitos del número al que apunta el enlace, o None si no se puede saber (p. ej. wa.link)."""
    partes = urlparse(href)
    host = (partes.hostname or "").removeprefix("www.")
    crudo = partes.path if host == "wa.me" else parse_qs(partes.query).get("phone", [""])[0]
    digitos = re.sub(r"\D", "", crudo)
    return digitos or None


def clasificar_numero(digitos: str) -> str:
    """'ok', 'sin_codigo' (falta el 51 de Perú) o 'invalido'."""
    if len(digitos) == 9 and digitos.startswith("9"):
        return "sin_codigo"
    if digitos.startswith("51"):
        return "ok" if len(digitos) == 11 and digitos[2] == "9" else "invalido"
    if 10 <= len(digitos) <= 15:
        return "ok"  # número de otro país con su código
    return "invalido"


def _revisar_whatsapp(p: Pagina) -> list[Hallazgo]:
    enlaces = [h for h in _hrefs(p) if es_enlace_whatsapp(h)]
    if not enlaces:
        return [
            Hallazgo(
                "whatsapp",
                C,
                Estado.FALLA,
                0,
                15,
                "No hay un botón de WhatsApp",
                "En Perú la mayoría de clientes prefiere escribir por WhatsApp antes que llamar "
                "o llenar un formulario. Sin el botón, tienen que copiar tu número a mano.",
                "Agrega un botón visible de WhatsApp (enlace wa.me/51 + tu número).",
            )  # fmt: skip
        ]
    presente = Hallazgo("whatsapp", C, Estado.OK, 10, 10, "Tiene botón de WhatsApp")
    numeros = {n for n in map(numero_whatsapp, enlaces) if n}
    if not numeros:
        return [
            presente,
            Hallazgo(
                "whatsapp_numero",
                C,
                Estado.OMITIDO,
                0,
                5,
                "El botón de WhatsApp usa un enlace acortado: no pudimos revisar el número",
            ),  # fmt: skip
        ]
    clases = {n: clasificar_numero(n) for n in numeros}
    malos = sorted(n for n, c in clases.items() if c != "ok")
    if not malos:
        numero = Hallazgo(
            "whatsapp_numero",
            C,
            Estado.OK,
            5,
            5,
            "El número de WhatsApp está bien escrito",
        )
    elif any(clases[n] == "sin_codigo" for n in malos):
        numero = Hallazgo(
            "whatsapp_numero", C, Estado.FALLA, 0, 5,
            "El botón de WhatsApp no tiene el código de Perú (51)",
            f"El enlace apunta a {', '.join(malos)}: sin el 51 adelante, WhatsApp no "
            "encuentra el chat y el cliente ve un error.",
            "Escribe el enlace como https://wa.me/51 seguido de los 9 dígitos, sin espacios.",
        )  # fmt: skip
    else:
        numero = Hallazgo(
            "whatsapp_numero", C, Estado.FALLA, 0, 5,
            "El número del botón de WhatsApp parece estar mal escrito",
            f"El enlace apunta a {', '.join(malos)}, que no es un celular válido.",
            "Revisa el número del enlace: debe ser 51 seguido de 9 dígitos que empiezan en 9.",
        )  # fmt: skip
    return [presente, numero]


def _revisar_telefono(p: Pagina) -> Hallazgo:
    if any(h.startswith("tel:") for h in _hrefs(p)):
        return Hallazgo("telefono", C, Estado.OK, 5, 5, "Se puede llamar tocando el número")
    if TELEFONO_EN_TEXTO.search(p.soup.get_text(" ")):
        return Hallazgo(
            "telefono", C, Estado.AVISO, 2, 5,
            "El teléfono aparece, pero no se puede tocar para llamar",
            "Desde el celular, el cliente tiene que memorizar o copiar el número.",
            "Convierte el número en un enlace de llamada (tel:+51...).",
        )  # fmt: skip
    return Hallazgo(
        "telefono", C, Estado.FALLA, 0, 5,
        "No encontramos un número de teléfono",
        "Algunos clientes, sobre todo los mayores, prefieren llamar.",
        "Muestra tu número y haz que se pueda tocar para llamar (tel:+51...).",
    )  # fmt: skip


def _revisar_ubicacion(p: Pagina) -> Hallazgo:
    fuentes = _hrefs(p) + [(f.get("src") or "") for f in p.soup.find_all("iframe")]
    if any(m in f for f in fuentes for m in DOMINIOS_MAPAS):
        return Hallazgo("ubicacion", C, Estado.OK, 5, 5, "Tiene un mapa o enlace para llegar")
    if PALABRAS_DIRECCION.search(p.soup.get_text(" ")):
        return Hallazgo(
            "ubicacion", C, Estado.AVISO, 2, 5,
            "La dirección está escrita, pero no hay un mapa",
            "Con un enlace a Google Maps el cliente abre la ruta en un toque.",
            "Agrega un botón «Cómo llegar» que abra tu ubicación en Google Maps.",
        )  # fmt: skip
    return Hallazgo(
        "ubicacion", C, Estado.FALLA, 0, 5,
        "No encontramos tu dirección ni un mapa",
        "Si el cliente no sabe dónde estás, no puede visitarte.",
        "Agrega tu dirección y un botón «Cómo llegar» a Google Maps. Si solo atiendes "
        "online o a domicilio, dilo claramente.",
    )  # fmt: skip


def revisar_contacto(p: Pagina) -> list[Hallazgo]:
    return [*_revisar_whatsapp(p), _revisar_telefono(p), _revisar_ubicacion(p)]
