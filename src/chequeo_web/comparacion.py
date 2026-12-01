"""Comparación con el chequeo anterior del mismo sitio: la base del plan de monitoreo."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from chequeo_web.modelos import Auditoria, Estado

PROBLEMA = {Estado.FALLA.value, Estado.AVISO.value}
CAIDA_ALERTA = 5  # puntos perdidos desde el chequeo anterior que ameritan avisar


@dataclass(frozen=True)
class Anterior:
    """Lo que se guardó del chequeo anterior (ver db.ultima_auditoria)."""

    fecha: datetime
    puntaje: int | None
    estados: dict[str, str]  # código del hallazgo → estado


@dataclass(frozen=True)
class Comparacion:
    fecha_anterior: datetime
    puntaje_anterior: int | None
    puntaje_actual: int | None
    resueltos: list[str] = field(default_factory=list)  # títulos actuales (en positivo)
    nuevos: list[str] = field(default_factory=list)  # problemas que antes no estaban
    nuevas_fallas: int = 0

    @property
    def diferencia(self) -> int | None:
        if self.puntaje_anterior is None or self.puntaje_actual is None:
            return None
        return self.puntaje_actual - self.puntaje_anterior

    @property
    def alerta(self) -> bool:
        """¿Hay que avisarle al cliente sin esperar al reporte del mes?"""
        empeoro = self.diferencia is not None and self.diferencia <= -CAIDA_ALERTA
        return empeoro or self.nuevas_fallas > 0


def comparar(anterior: Anterior, actual: Auditoria) -> Comparacion:
    resueltos, nuevos, nuevas_fallas = [], [], 0
    for h in actual.hallazgos:
        antes = anterior.estados.get(h.codigo)
        # Sin dato previo o algo que no se pudo medir en alguno de los dos: no se compara.
        if antes is None or antes == Estado.OMITIDO.value or h.estado is Estado.OMITIDO:
            continue
        ahora_problema = h.estado.value in PROBLEMA
        if antes in PROBLEMA and h.estado is Estado.OK:
            resueltos.append(h.titulo)
        elif antes == Estado.OK.value and ahora_problema:
            nuevos.append(h.titulo)
            nuevas_fallas += h.estado is Estado.FALLA
        elif antes == Estado.AVISO.value and h.estado is Estado.FALLA:
            nuevos.append(h.titulo)  # empeoró de aviso a falla
            nuevas_fallas += 1
    return Comparacion(
        anterior.fecha, anterior.puntaje, actual.puntaje, resueltos, nuevos, nuevas_fallas
    )
