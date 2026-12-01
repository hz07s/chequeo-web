"""Línea de comandos: chequeo-web auditar | lote | monitorear | historial | exportar."""

from __future__ import annotations

import argparse
import csv
import os
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from chequeo_web import db
from chequeo_web.auditoria import auditar
from chequeo_web.comparacion import Comparacion, comparar
from chequeo_web.modelos import Auditoria, Estado
from chequeo_web.pagina import SitioInaccesible
from chequeo_web.reporte import guardar_reporte

MARCAS = {
    Estado.OK: "[ok]   ",
    Estado.AVISO: "[aviso]",
    Estado.FALLA: "[falla]",
    Estado.OMITIDO: "[--]   ",
}


def _resumen(a: Auditoria) -> None:
    print(f"\n{a.negocio}  ·  {a.url_final}")
    print(f"Puntaje: {a.puntaje}/100 ({a.nivel})  ·  {a.segundos} s\n")
    for h in a.hallazgos:
        print(f"  {MARCAS[h.estado]} {h.categoria.value:<15} {h.titulo}")


def _opciones_comunes(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--sin-navegador",
        action="store_true",
        help="no abre Chrome: más rápido, pero sin celular, velocidad ni PDF",
    )
    p.add_argument("--salida", type=Path, default=Path("reportes"), help="carpeta de reportes")
    p.add_argument(
        "--contacto",
        default=os.environ.get("CHEQUEO_CONTACTO"),
        help="texto de contacto al final del reporte (o variable CHEQUEO_CONTACTO)",
    )
    p.add_argument("--db", type=Path, default=db.RUTA_POR_DEFECTO, help="base SQLite")  # fmt: skip


def _ahora() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def _procesar(
    conexion: sqlite3.Connection,
    url: str,
    negocio: str | None,
    rubro: str | None,
    distrito: str | None,
    args: argparse.Namespace,
    con_reporte: bool = True,
) -> tuple[Auditoria, Comparacion | None, Path | None]:
    """Audita, compara con el chequeo anterior, guarda y (opcional) genera el reporte."""
    a = auditar(url, negocio, con_navegador=not args.sin_navegador)
    anterior = db.ultima_auditoria(conexion, a.url_final)  # antes de guardar la nueva
    comparacion = comparar(anterior, a) if anterior else None
    db.guardar(conexion, a, rubro, distrito)
    reporte = None
    if con_reporte:
        reporte = guardar_reporte(
            a, args.salida, args.contacto, pdf=a.con_navegador, comparacion=comparacion
        )
    return a, comparacion, reporte


def _texto_cambio(c: Comparacion | None) -> str:
    if c is None or c.diferencia is None:
        return ""
    return f" ({c.diferencia:+d} desde el {c.fecha_anterior:%d/%m})"


def _cmd_auditar(args: argparse.Namespace) -> int:
    conexion = db.conectar(args.db)
    try:
        a, c, reporte = _procesar(conexion, args.url, args.negocio, args.rubro, args.distrito, args)
    except (SitioInaccesible, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    finally:
        conexion.close()
    _resumen(a)
    if c:
        print(f"\nDesde el chequeo anterior:{_texto_cambio(c)}")
        for t in c.resueltos:
            print(f"  + {t}")
        for t in c.nuevos:
            print(f"  - {t}")
    print(f"\nReporte: {reporte}")
    return 0


def _leer_csv(archivo: Path) -> list[dict[str, str]]:
    """CSV con columnas url, negocio, rubro, distrito (solo url es obligatoria)."""
    with archivo.open(encoding="utf-8-sig", newline="") as f:
        filas = [fila for fila in csv.DictReader(f) if (fila.get("url") or "").strip()]
    return [{k: (v or "").strip() for k, v in fila.items() if k} for fila in filas]


def _recorrer(args: argparse.Namespace, con_reporte: bool) -> list[str]:
    """Audita cada fila del CSV. Devuelve las alertas (sitios caídos o que empeoraron)."""
    filas = _leer_csv(args.archivo)
    conexion = db.conectar(args.db)
    alertas, errores = [], 0
    for i, fila in enumerate(filas, 1):
        nombre = fila.get("negocio") or fila["url"]
        print(f"\n[{i}/{len(filas)}] {nombre}")
        try:
            a, c, _ = _procesar(conexion, fila["url"], fila.get("negocio") or None,
                                fila.get("rubro") or None, fila.get("distrito") or None,
                                args, con_reporte)  # fmt: skip
        except (SitioInaccesible, ValueError) as error:
            errores += 1
            print(f"  No se pudo auditar: {error}")
            db.guardar_error(conexion, _ahora(), fila["url"], str(error),
                             fila.get("negocio") or None, fila.get("rubro") or None,
                             fila.get("distrito") or None)  # fmt: skip
            alertas.append(f"{nombre}: la página no abre ({error})")
            continue
        print(f"  {a.puntaje}/100 ({a.nivel}){_texto_cambio(c)}")
        if c and c.alerta:
            detalle = "; ".join(c.nuevos) or "bajó el puntaje"
            alertas.append(f"{nombre}: {c.puntaje_anterior} → {c.puntaje_actual}. {detalle}")
    conexion.close()
    print(f"\nListo: {len(filas) - errores} auditados, {errores} sin respuesta.")
    return alertas


def _cmd_lote(args: argparse.Namespace) -> int:
    _recorrer(args, con_reporte=not args.solo_datos)
    return 0


def _cmd_monitorear(args: argparse.Namespace) -> int:
    """Chequeo periódico de los clientes: reporte comparado para cada uno y alertas."""
    alertas = _recorrer(args, con_reporte=True)
    if not alertas:
        print("Sin alertas: ningún sitio empeoró.")
        return 0
    print(f"\nALERTAS ({len(alertas)}):")
    for alerta in alertas:
        print(f"  ! {alerta}")
    if args.alertas:
        args.alertas.parent.mkdir(parents=True, exist_ok=True)
        args.alertas.write_text(f"Alertas del {_ahora()}\n" + "\n".join(alertas) + "\n", "utf-8")
    return 2  # código distinto de 0: la tarea programada puede avisar


def _cmd_historial(args: argparse.Namespace) -> int:
    with db.conectar(args.db) as conexion:
        filas = db.historial(conexion, args.limite)
    if not filas:
        print("Todavía no hay auditorías.")
    for id_, fecha, negocio, url, puntos, error in filas:
        resultado = f"{puntos:>3}/100" if puntos is not None else f"error: {error}"
        print(f"{id_:>4}  {fecha}  {resultado}  {negocio or ''}  {url}")
    return 0


def _cmd_exportar(args: argparse.Namespace) -> int:
    with db.conectar(args.db) as conexion:
        for ruta in db.exportar(conexion, args.carpeta):
            print(ruta)
    return 0


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chequeo-web",
        description="Audita la web de un negocio y genera un reporte PDF.",
    )
    sub = parser.add_subparsers(dest="comando", required=True)

    p = sub.add_parser("auditar", help="audita una página y genera su reporte")
    p.add_argument("url")
    p.add_argument("--negocio", help="nombre del negocio para el reporte")
    p.add_argument("--rubro")
    p.add_argument("--distrito")
    _opciones_comunes(p)
    p.set_defaults(func=_cmd_auditar)

    p = sub.add_parser("lote", help="audita todas las páginas de un CSV")
    p.add_argument("archivo", type=Path)
    p.add_argument(
        "--solo-datos",
        action="store_true",
        help="guarda en la base sin generar reportes",
    )
    _opciones_comunes(p)
    p.set_defaults(func=_cmd_lote)

    p = sub.add_parser("monitorear", help="chequeo periódico con comparación y alertas")
    p.add_argument("archivo", type=Path, help="CSV de clientes (url, negocio, rubro, distrito)")
    p.add_argument("--alertas", type=Path, help="archivo donde escribir las alertas, si hay")
    _opciones_comunes(p)
    p.set_defaults(func=_cmd_monitorear)

    p = sub.add_parser("historial", help="últimas auditorías guardadas")
    p.add_argument("--limite", type=int, default=20)
    p.add_argument("--db", type=Path, default=db.RUTA_POR_DEFECTO)
    p.set_defaults(func=_cmd_historial)

    p = sub.add_parser("exportar", help="exporta la base a CSV (para Excel o Power BI)")
    p.add_argument("carpeta", type=Path, nargs="?", default=Path("data/exportado"))
    p.add_argument("--db", type=Path, default=db.RUTA_POR_DEFECTO)
    p.set_defaults(func=_cmd_exportar)
    return parser


def main(argv: list[str] | None = None) -> None:
    # La consola de Windows no siempre usa UTF-8 (p. ej. con la salida redirigida).
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8")
    args = construir_parser().parse_args(argv)
    sys.exit(args.func(args))
