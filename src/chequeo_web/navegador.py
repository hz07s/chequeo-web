"""Mediciones con Chrome real (Selenium): celular, velocidad, capturas y el PDF del reporte.

Sin time.sleep: solo esperas explícitas, igual que en qa-insights.
"""

from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.print_page_options import PrintOptions
from selenium.webdriver.support.ui import WebDriverWait

ANCHO_MOVIL, ALTO_MOVIL = 390, 844  # un celular Android/iPhone típico
UA_MOVIL = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0 Mobile Safari/537.36 ChequeoWeb/0.1"
)
ESPERA_CARGA = 45

# Cuenta los elementos con texto propio visible y cuántos tienen letra menor a 12 px.
JS_METRICAS = """
const conTexto = [...document.body.querySelectorAll('*')].filter(e =>
  e.offsetParent !== null &&
  [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 2));
const pequenos = conTexto.filter(e => parseFloat(getComputedStyle(e).fontSize) < 12);
const nav = performance.getEntriesByType('navigation')[0];
return {
  ancho_ventana: document.documentElement.clientWidth,  // ancho de diseño, no cambia con el zoom
  ancho_contenido: Math.max(document.documentElement.scrollWidth, document.body.scrollWidth),
  textos: conTexto.length,
  textos_pequenos: pequenos.length,
  ms_carga: nav ? nav.loadEventEnd : 0,
};
"""
JS_CARGA_TERMINADA = """
const nav = performance.getEntriesByType('navigation')[0];
return document.readyState === 'complete' && (!nav || nav.loadEventEnd > 0);
"""


@dataclass(frozen=True)
class DatosNavegador:
    ancho_ventana: int
    ancho_contenido: int
    textos: int
    textos_pequenos: int
    segundos_carga: float
    bytes_transferidos: int
    mas_pesados: tuple[tuple[str, int], ...] = ()  # (url, bytes) de los archivos más grandes
    captura_movil: bytes = b""
    captura_escritorio: bytes = b""


def crear_driver(movil: bool = False) -> webdriver.Chrome:
    opciones = Options()
    if os.environ.get("HEADLESS", "1") != "0":
        opciones.add_argument("--headless=new")
    opciones.add_argument("--window-size=1366,900")
    opciones.add_argument("--hide-scrollbars")
    opciones.add_argument("--no-sandbox")  # necesario en el CI de Linux
    opciones.add_argument("--disable-dev-shm-usage")
    if movil:
        opciones.add_experimental_option(
            "mobileEmulation",
            {
                "deviceMetrics": {
                    "width": ANCHO_MOVIL,
                    "height": ALTO_MOVIL,
                    "pixelRatio": 2,
                },
                "userAgent": UA_MOVIL,
            },
        )
    # El registro de red permite sumar los bytes que realmente se descargaron.
    opciones.set_capability("goog:loggingPrefs", {"performance": "ALL"})
    driver = webdriver.Chrome(options=opciones)
    driver.set_page_load_timeout(ESPERA_CARGA)
    return driver


def analizar_red(registro: list[dict], top: int = 3) -> tuple[int, list[tuple[str, int]]]:
    """Total transferido y archivos más pesados, según el registro de red de Chrome (CDP)."""
    urls: dict[str, str] = {}
    tamanos: dict[str, int] = {}
    for entrada in registro:
        try:
            mensaje = json.loads(entrada["message"])["message"]
        except (KeyError, TypeError, ValueError):
            continue
        params = mensaje.get("params", {})
        if mensaje.get("method") == "Network.responseReceived":
            urls[params["requestId"]] = params["response"]["url"]
        elif mensaje.get("method") == "Network.loadingFinished":
            tamanos[params["requestId"]] = int(params.get("encodedDataLength", 0))
    pesados = sorted(tamanos.items(), key=lambda par: par[1], reverse=True)[:top]
    return sum(tamanos.values()), [(urls.get(r, "?"), b) for r, b in pesados]


def _abrir(driver: webdriver.Chrome, url: str) -> None:
    driver.get(url)
    WebDriverWait(driver, ESPERA_CARGA).until(lambda d: d.execute_script(JS_CARGA_TERMINADA))


def medir(url: str) -> DatosNavegador:
    movil = crear_driver(movil=True)
    try:
        _abrir(movil, url)
        m = movil.execute_script(JS_METRICAS)
        bytes_red, pesados = analizar_red(movil.get_log("performance"))
        captura_movil = movil.get_screenshot_as_png()
    finally:
        movil.quit()

    escritorio = crear_driver()
    try:
        _abrir(escritorio, url)
        captura_escritorio = escritorio.get_screenshot_as_png()
    finally:
        escritorio.quit()

    return DatosNavegador(
        ancho_ventana=int(m["ancho_ventana"]),
        ancho_contenido=int(m["ancho_contenido"]),
        textos=int(m["textos"]),
        textos_pequenos=int(m["textos_pequenos"]),
        segundos_carga=round(float(m["ms_carga"]) / 1000, 2),
        bytes_transferidos=bytes_red,
        mas_pesados=tuple(pesados),
        captura_movil=captura_movil,
        captura_escritorio=captura_escritorio,
    )


def html_a_pdf(html: Path, pdf: Path) -> Path:
    """Imprime el reporte HTML a PDF con el mismo Chrome: sin dependencias extra."""
    driver = crear_driver()
    try:
        _abrir(driver, html.resolve().as_uri())
        opciones = PrintOptions()
        opciones.background = True
        opciones.page_width, opciones.page_height = 21.0, 29.7  # A4 en cm
        for lado in ("top", "bottom", "left", "right"):
            setattr(opciones, f"margin_{lado}", 1.0)
        pdf.write_bytes(base64.b64decode(driver.print_page(opciones)))
    finally:
        driver.quit()
    return pdf
