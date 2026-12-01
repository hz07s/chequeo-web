"""Modelo de datos: un hallazgo por revisión y la auditoría que los agrupa."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class Estado(StrEnum):
    OK = "ok"
    AVISO = "aviso"
    FALLA = "falla"
    OMITIDO = "omitido"  # no se pudo medir: no suma ni resta


class Categoria(StrEnum):
    SEGURIDAD = "Seguridad"
    CONTACTO = "Contacto"
    MOVIL = "Celular"
    VELOCIDAD = "Velocidad"
    BUSCADORES = "Google y redes"
    ENLACES = "Enlaces"


@dataclass(frozen=True)
class Hallazgo:
    """Resultado de una revisión, redactado para alguien que no es técnico.

    titulo: qué encontramos. detalle: por qué importa. recomendacion: qué hacer.
    """

    codigo: str
    categoria: Categoria
    estado: Estado
    puntos: float
    maximo: float
    titulo: str
    detalle: str = ""
    recomendacion: str = ""

    def __post_init__(self) -> None:
        if not 0 <= self.puntos <= self.maximo:
            raise ValueError(f"{self.codigo}: puntos {self.puntos} fuera de 0..{self.maximo}")

    @property
    def perdidos(self) -> float:
        return 0 if self.estado is Estado.OMITIDO else self.maximo - self.puntos


def puntaje(hallazgos: list[Hallazgo]) -> int | None:
    """Puntaje 0-100 sobre lo que sí se pudo medir (los omitidos no cuentan)."""
    medidos = [h for h in hallazgos if h.estado is not Estado.OMITIDO]
    maximo = sum(h.maximo for h in medidos)
    if maximo == 0:
        return None
    return round(100 * sum(h.puntos for h in medidos) / maximo)


def nivel(valor: int | None) -> str:
    if valor is None:
        return "Sin datos"
    if valor >= 85:
        return "Muy bien"
    if valor >= 65:
        return "Aceptable"
    if valor >= 40:
        return "Necesita mejoras"
    return "Crítico"


@dataclass
class Auditoria:
    url: str
    url_final: str
    negocio: str
    hallazgos: list[Hallazgo]
    fecha: datetime = field(default_factory=lambda: datetime.now().replace(microsecond=0))
    con_navegador: bool = True
    segundos: float = 0.0
    captura_movil: bytes | None = None
    captura_escritorio: bytes | None = None

    @property
    def puntaje(self) -> int | None:
        return puntaje(self.hallazgos)

    @property
    def nivel(self) -> str:
        return nivel(self.puntaje)

    def por_categoria(self) -> dict[Categoria, list[Hallazgo]]:
        grupos: dict[Categoria, list[Hallazgo]] = {c: [] for c in Categoria}
        for h in self.hallazgos:
            grupos[h.categoria].append(h)
        return {c: hs for c, hs in grupos.items() if hs}

    def urgentes(self, n: int = 3) -> list[Hallazgo]:
        """Los problemas que más puntos le quitan al sitio."""
        problemas = [h for h in self.hallazgos if h.estado in (Estado.FALLA, Estado.AVISO)]
        # A igual puntaje perdido, primero las fallas que los avisos.
        orden = lambda h: (h.perdidos, h.estado is Estado.FALLA)  # noqa: E731
        return sorted(problemas, key=orden, reverse=True)[:n]
