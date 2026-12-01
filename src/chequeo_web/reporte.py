"""Reporte para el dueño del negocio: HTML con Jinja2 → PDF con Chrome."""

from __future__ import annotations

import base64
import re
import unicodedata
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, PackageLoader, select_autoescape

from chequeo_web.comparacion import Comparacion
from chequeo_web.modelos import Auditoria, Estado, puntaje
from chequeo_web.navegador import ANCHO_MOVIL, html_a_pdf

MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre"
ICONOS = {"ok": "✓", "aviso": "!", "falla": "✕", "omitido": "–"}


def color(valor: int | None) -> str:
    if valor is None:
        return "#8a92a3"
    if valor >= 85:
        return "#1a7f37"
    if valor >= 65:
        return "#4f7a12"
    if valor >= 40:
        return "#b35900"
    return "#c62828"


def slug(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-") or "sitio"


def fecha_larga(fecha: datetime) -> str:
    return f"{fecha.day} de {MESES.split()[fecha.month - 1]} de {fecha.year}"


def generar_html(
    a: Auditoria, contacto: str | None = None, comparacion: Comparacion | None = None
) -> str:
    entorno = Environment(
        loader=PackageLoader("chequeo_web", "plantillas"),
        autoescape=select_autoescape(),
    )
    problemas = [h for h in a.hallazgos if h.estado in (Estado.FALLA, Estado.AVISO)]
    return entorno.get_template("reporte.html.j2").render(
        a=a,
        fecha=fecha_larga(a.fecha),
        comp=comparacion,
        fecha_anterior=fecha_larga(comparacion.fecha_anterior) if comparacion else "",
        color_nivel=color(a.puntaje),
        n_problemas=len(problemas),
        n_fallas=sum(h.estado is Estado.FALLA for h in problemas),
        categorias=[
            {"nombre": c.value, "puntaje": (p := puntaje(hs)), "color": color(p)}
            for c, hs in a.por_categoria().items()
        ],
        urgentes=a.urgentes(),
        iconos=ICONOS,
        captura_movil=_b64(a.captura_movil),
        captura_escritorio=_b64(a.captura_escritorio),
        contacto=contacto,
        ancho_movil=ANCHO_MOVIL,
    )


def _b64(png: bytes | None) -> str:
    return base64.b64encode(png).decode() if png else ""


def guardar_reporte(
    a: Auditoria,
    carpeta: Path,
    contacto: str | None = None,
    pdf: bool = True,
    comparacion: Comparacion | None = None,
) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    base = carpeta / f"{slug(a.negocio)}-{a.fecha:%Y%m%d}"
    html = base.with_suffix(".html")
    html.write_text(generar_html(a, contacto, comparacion), encoding="utf-8")
    return html_a_pdf(html, base.with_suffix(".pdf")) if pdf else html
