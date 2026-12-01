"""Orquesta una auditoría completa: descargar, medir, revisar y puntuar."""

from __future__ import annotations

import time
from urllib.parse import urlparse

from selenium.common.exceptions import WebDriverException

from chequeo_web import revisiones
from chequeo_web.modelos import Auditoria
from chequeo_web.navegador import DatosNavegador, medir
from chequeo_web.pagina import Pagina, descargar
from chequeo_web.revisiones.enlaces import Comprobador


def evaluar(
    pagina: Pagina,
    datos: DatosNavegador | None,
    comprobar_enlace: Comprobador | None = None,
):
    """Corre todas las revisiones. Separado de `auditar` para probarlo sin red."""
    return [
        *revisiones.revisar_seguridad(pagina),
        *revisiones.revisar_contacto(pagina),
        *revisiones.revisar_movil(pagina, datos),
        *revisiones.revisar_velocidad(datos),
        *revisiones.revisar_buscadores(pagina),
        *revisiones.revisar_enlaces(pagina, comprobar_enlace),
    ]


def auditar(url: str, negocio: str | None = None, con_navegador: bool = True) -> Auditoria:
    inicio = time.perf_counter()
    pagina = descargar(url)
    datos = None
    if con_navegador:
        try:
            datos = medir(pagina.url_final)
        except WebDriverException as error:
            # Sin Chrome igual se entrega un reporte; esas revisiones quedan como omitidas.
            print(f"Aviso: no se pudo medir con Chrome ({error.msg}). Sigo sin navegador.")
    return Auditoria(
        url=pagina.url_pedida,
        url_final=pagina.url_final,
        negocio=negocio or urlparse(pagina.url_final).hostname or pagina.url_final,
        hallazgos=evaluar(pagina, datos),
        con_navegador=datos is not None,
        segundos=round(time.perf_counter() - inicio, 1),
        captura_movil=datos.captura_movil if datos else None,
        captura_escritorio=datos.captura_escritorio if datos else None,
    )
