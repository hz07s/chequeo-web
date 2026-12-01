"""Revisiones: cada función recibe lo medido y devuelve hallazgos con puntos.

Puntaje máximo por categoría (suma 100):
Seguridad 15 · Contacto 25 · Celular 20 · Velocidad 15 · Google y redes 15 · Enlaces 10.
"""

from chequeo_web.revisiones.buscadores import revisar_buscadores
from chequeo_web.revisiones.contacto import revisar_contacto
from chequeo_web.revisiones.enlaces import revisar_enlaces
from chequeo_web.revisiones.movil import revisar_movil
from chequeo_web.revisiones.seguridad import revisar_seguridad
from chequeo_web.revisiones.velocidad import revisar_velocidad

__all__ = [
    "revisar_buscadores",
    "revisar_contacto",
    "revisar_enlaces",
    "revisar_movil",
    "revisar_seguridad",
    "revisar_velocidad",
]
