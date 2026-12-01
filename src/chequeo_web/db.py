"""Guarda las auditorías en SQLite y las exporta a CSV."""

from __future__ import annotations

import csv
import sqlite3
from datetime import datetime
from importlib.resources import files
from pathlib import Path

from chequeo_web.comparacion import Anterior
from chequeo_web.modelos import Auditoria

RUTA_POR_DEFECTO = Path("data/chequeo.db")


def conectar(ruta: Path = RUTA_POR_DEFECTO) -> sqlite3.Connection:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    conexion = sqlite3.connect(ruta)
    conexion.execute("PRAGMA foreign_keys = ON")
    conexion.executescript(files("chequeo_web").joinpath("esquema.sql").read_text("utf-8"))
    return conexion


def guardar(
    conexion: sqlite3.Connection,
    auditoria: Auditoria,
    rubro: str | None = None,
    distrito: str | None = None,
) -> int:
    with conexion:
        cursor = conexion.execute(
            "INSERT INTO auditoria (fecha, negocio, rubro, distrito, url, url_final, puntaje,"
            " con_navegador, segundos_auditoria) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                auditoria.fecha.isoformat(),
                auditoria.negocio,
                rubro,
                distrito,
                auditoria.url,
                auditoria.url_final,
                auditoria.puntaje,
                int(auditoria.con_navegador),
                auditoria.segundos,
            ),
        )
        auditoria_id = cursor.lastrowid
        conexion.executemany(
            "INSERT INTO hallazgo VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (auditoria_id, h.codigo, h.categoria.value, h.estado.value, h.puntos, h.maximo,
                 h.titulo)
                for h in auditoria.hallazgos
            ],
        )  # fmt: skip
    return auditoria_id


def guardar_error(
    conexion: sqlite3.Connection,
    fecha: str,
    url: str,
    error: str,
    negocio: str | None = None,
    rubro: str | None = None,
    distrito: str | None = None,
) -> int:
    """Un sitio caído también es un dato para el estudio."""
    with conexion:
        cursor = conexion.execute(
            "INSERT INTO auditoria (fecha, negocio, rubro, distrito, url, error)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (fecha, negocio, rubro, distrito, url, error),
        )
    return cursor.lastrowid


def ultima_auditoria(conexion: sqlite3.Connection, url_final: str) -> Anterior | None:
    """El último chequeo exitoso del sitio. Llamar ANTES de guardar el nuevo."""
    fila = conexion.execute(
        "SELECT id, fecha, puntaje FROM auditoria WHERE url_final = ? AND error IS NULL"
        " ORDER BY fecha DESC, id DESC LIMIT 1",
        (url_final,),
    ).fetchone()
    if fila is None:
        return None
    estados = dict(
        conexion.execute("SELECT codigo, estado FROM hallazgo WHERE auditoria_id = ?", (fila[0],))
    )
    return Anterior(datetime.fromisoformat(fila[1]), fila[2], estados)


def historial(conexion: sqlite3.Connection, limite: int = 20) -> list[tuple]:
    return conexion.execute(
        "SELECT id, fecha, negocio, url, puntaje, error FROM auditoria"
        " ORDER BY fecha DESC, id DESC LIMIT ?",
        (limite,),
    ).fetchall()


def exportar(conexion: sqlite3.Connection, carpeta: Path) -> list[Path]:
    carpeta.mkdir(parents=True, exist_ok=True)
    creados = []
    for nombre in ("auditoria", "hallazgo", "v_problemas_frecuentes"):
        cursor = conexion.execute(f"SELECT * FROM {nombre}")  # nombres fijos, no del usuario
        ruta = carpeta / f"{nombre}.csv"
        # utf-8-sig: Excel y Power BI reconocen las tildes sin configurar nada.
        with ruta.open("w", newline="", encoding="utf-8-sig") as archivo:
            escritor = csv.writer(archivo)
            escritor.writerow(c[0] for c in cursor.description)
            escritor.writerows(cursor)
        creados.append(ruta)
    return creados
