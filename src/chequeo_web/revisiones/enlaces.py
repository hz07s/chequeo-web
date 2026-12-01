"""Enlaces rotos: botones que llevan a una página de error."""

from __future__ import annotations

import warnings
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urldefrag, urljoin, urlparse

import requests
from urllib3.exceptions import InsecureRequestWarning

from chequeo_web.modelos import Categoria, Estado, Hallazgo
from chequeo_web.pagina import TIMEOUT, Pagina, nueva_sesion

C = Categoria.ENLACES
MAX_ENLACES = 40
# Códigos que significan «este sitio no deja entrar a robots», no «la página no existe».
# Redes como Instagram o LinkedIn responden así aunque el perfil exista.
NO_VERIFICABLE = {401, 403, 405, 429, 999}
IGNORAR = ("#", "mailto:", "tel:", "javascript:", "whatsapp:", "sms:")

Comprobador = Callable[[str], int | None]  # código HTTP, o None si no se pudo conectar


def extraer_enlaces(p: Pagina, limite: int = MAX_ENLACES) -> list[str]:
    vistos: dict[str, None] = {}  # dict para quitar duplicados sin perder el orden
    for a in p.soup.find_all("a"):
        href = (a.get("href") or "").strip()
        if not href or href.startswith(IGNORAR):
            continue
        absoluto, _ = urldefrag(urljoin(p.url_final, href))
        if urlparse(absoluto).scheme in ("http", "https"):
            vistos.setdefault(absoluto)
    return list(vistos)[:limite]


def clasificar(codigo: int | None) -> str:
    """'ok', 'roto' o 'no_verificable'."""
    if codigo is None:
        return "roto"
    if codigo in NO_VERIFICABLE:
        return "no_verificable"
    return "roto" if codigo >= 400 else "ok"


def comprobar_http(url: str, sesion: requests.Session) -> int | None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", InsecureRequestWarning)
        try:
            r = sesion.head(url, timeout=TIMEOUT, allow_redirects=True, verify=False)
            if r.status_code in (403, 405, 501):  # hay servidores que no aceptan HEAD
                r = sesion.get(
                    url,
                    timeout=TIMEOUT,
                    allow_redirects=True,
                    verify=False,
                    stream=True,
                )
                r.close()
            return r.status_code
        except requests.RequestException:
            return None


def puntos_por_rotos(rotos: int) -> int:
    if rotos == 0:
        return 10
    if rotos == 1:
        return 6
    return 3 if rotos <= 3 else 0


def revisar_enlaces(p: Pagina, comprobar: Comprobador | None = None) -> list[Hallazgo]:
    enlaces = extraer_enlaces(p)
    if not enlaces:
        return [Hallazgo("enlaces_rotos", C, Estado.OMITIDO, 0, 10, "La página no tiene enlaces")]
    if comprobar is None:
        sesion = nueva_sesion()

        def comprobar(url: str) -> int | None:
            return comprobar_http(url, sesion)

    with ThreadPoolExecutor(max_workers=8) as hilos:
        codigos = list(hilos.map(comprobar, enlaces))
    rotos = [u for u, c in zip(enlaces, codigos, strict=True) if clasificar(c) == "roto"]
    if not rotos:
        return [
            Hallazgo(
                "enlaces_rotos",
                C,
                Estado.OK,
                10,
                10,
                f"Los {len(enlaces)} enlaces revisados funcionan",
            )  # fmt: skip
        ]
    lista = ", ".join(rotos[:5]) + (f" y {len(rotos) - 5} más" if len(rotos) > 5 else "")
    return [
        Hallazgo(
            "enlaces_rotos",
            C,
            Estado.AVISO if len(rotos) == 1 else Estado.FALLA,
            puntos_por_rotos(len(rotos)),
            10,
            f"{len(rotos)} de {len(enlaces)} enlaces llevan a una página de error",
            f"Un botón que no funciona da imagen de negocio descuidado. Rotos: {lista}.",
            "Corrige o quita esos enlaces.",
        )  # fmt: skip
    ]
