"""Descarga de la página principal con requests (sin navegador)."""

from __future__ import annotations

import time
import warnings
from dataclasses import dataclass, field
from urllib.parse import urlparse, urlunparse

import requests
from bs4 import BeautifulSoup
from urllib3.exceptions import InsecureRequestWarning

# Algunos hostings bloquean clientes que no parecen navegadores: nos presentamos como Chrome,
# pero con una marca propia para ser identificables en sus registros.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0 Safari/537.36 ChequeoWeb/0.1"
)
TIMEOUT = 15


class SitioInaccesible(Exception):
    """La página no responde o responde con error: no hay nada que auditar."""


def normalizar_url(url: str) -> str:
    url = url.strip()
    if not url:
        raise ValueError("La URL está vacía")
    if "://" not in url:
        url = "https://" + url
    partes = urlparse(url)
    host = partes.hostname or ""
    if partes.scheme not in ("http", "https") or ("." not in host and host != "localhost"):
        raise ValueError(f"URL no válida: {url}")
    return urlunparse(partes._replace(path=partes.path or "/"))


def nueva_sesion() -> requests.Session:
    sesion = requests.Session()
    sesion.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "es-PE,es;q=0.9"})
    return sesion


@dataclass
class Pagina:
    url_pedida: str
    url_final: str
    estado_http: int
    html: str
    segundos: float
    certificado_valido: bool = True
    redirige_a_https: bool | None = None  # None: no se pudo comprobar
    soup: BeautifulSoup = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.soup = BeautifulSoup(self.html, "html.parser")

    @property
    def usa_https(self) -> bool:
        return self.url_final.startswith("https://")

    @classmethod
    def desde_html(cls, html: str, url: str = "https://negocio.pe/") -> Pagina:
        """Atajo para pruebas unitarias: una página ya descargada."""
        return cls(url, url, 200, html, 0.1, redirige_a_https=True)


def _get(sesion: requests.Session, url: str, verificar: bool = True) -> requests.Response:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", InsecureRequestWarning)
        return sesion.get(url, timeout=TIMEOUT, verify=verificar)


def descargar(url: str, sesion: requests.Session | None = None) -> Pagina:
    url = normalizar_url(url)
    sesion = sesion or nueva_sesion()
    certificado_valido = True
    inicio = time.perf_counter()
    try:
        try:
            respuesta = _get(sesion, url)
        except requests.exceptions.SSLError:
            # El sitio existe pero su candado está mal: lo auditamos igual y lo reportamos.
            certificado_valido = False
            respuesta = _get(sesion, url, verificar=False)
        except requests.ConnectionError:
            if not url.startswith("https://"):
                raise
            # Muchos sitios pequeños solo responden por http.
            respuesta = _get(sesion, "http://" + url.removeprefix("https://"))
    except requests.RequestException as error:
        raise SitioInaccesible(f"No se pudo abrir {url}: {error}") from error
    segundos = time.perf_counter() - inicio

    if respuesta.status_code >= 400:
        raise SitioInaccesible(f"{url} responde con error {respuesta.status_code}")
    if "charset" not in respuesta.headers.get("Content-Type", "").lower():
        respuesta.encoding = respuesta.apparent_encoding

    pagina = Pagina(
        url,
        respuesta.url,
        respuesta.status_code,
        respuesta.text,
        segundos,
        certificado_valido,
    )
    pagina.redirige_a_https = comprobar_redireccion(pagina.url_final, sesion)
    return pagina


def comprobar_redireccion(url_final: str, sesion: requests.Session) -> bool | None:
    """¿Quien escribe la dirección con http:// termina en la versión segura?"""
    partes = urlparse(url_final)
    if partes.scheme != "https":
        return False
    try:
        respuesta = _get(sesion, urlunparse(partes._replace(scheme="http")), verificar=False)
    except requests.RequestException:
        return None
    return respuesta.url.startswith("https://")
