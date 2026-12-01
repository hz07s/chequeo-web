"""¿Cuánto tarda en cargar y cuánto pesa? Medido con Chrome emulando un celular."""

from __future__ import annotations

from chequeo_web.modelos import Categoria, Estado, Hallazgo
from chequeo_web.navegador import DatosNavegador

C = Categoria.VELOCIDAD
MB = 1024 * 1024
POR_QUE_RAPIDO = (
    "Más de la mitad de las personas abandona una página que tarda más de 3 segundos "
    "en el celular, y con datos móviles suele tardar todavía más que en esta medición."
)


def _revisar_carga(d: DatosNavegador | None) -> Hallazgo:
    if d is None:
        return Hallazgo("tiempo_carga", C, Estado.OMITIDO, 0, 10, "No se midió el tiempo de carga")
    s = d.segundos_carga
    if s <= 3:
        return Hallazgo("tiempo_carga", C, Estado.OK, 10, 10, f"Carga rápido ({s:.1f} s)")
    if s <= 6:
        return Hallazgo(
            "tiempo_carga", C, Estado.AVISO, 5, 10, f"Tarda {s:.1f} s en cargar",
            POR_QUE_RAPIDO,
            "Comprime las fotos y quita lo que no se usa (videos de fondo, plugins).",
        )  # fmt: skip
    return Hallazgo(
        "tiempo_carga", C, Estado.FALLA, 0, 10, f"Tarda {s:.1f} s en cargar: es muy lento",
        POR_QUE_RAPIDO,
        "Comprime las fotos, quita plugins y considera un hosting más rápido.",
    )  # fmt: skip


def _pesados(d: DatosNavegador) -> str:
    grandes = [(url, b) for url, b in d.mas_pesados if b >= 0.5 * MB]
    if not grandes:
        return ""
    lista = "; ".join(
        f"{url.rsplit('/', 1)[-1][:60] or url} ({b / MB:.1f} MB)" for url, b in grandes
    )
    return f" Lo que más pesa: {lista}."


def _revisar_peso(d: DatosNavegador | None) -> Hallazgo:
    if d is None or d.bytes_transferidos <= 0:
        return Hallazgo("peso", C, Estado.OMITIDO, 0, 5, "No se midió el peso de la página")
    mb = d.bytes_transferidos / MB
    if mb <= 3:
        return Hallazgo("peso", C, Estado.OK, 5, 5, f"La página es liviana ({mb:.1f} MB)")
    leve = mb <= 6
    return Hallazgo(
        "peso", C, Estado.AVISO if leve else Estado.FALLA, 2 if leve else 0, 5,
        f"Abrir la página consume {mb:.1f} MB de datos",
        "Muchos clientes navegan con paquetes de datos: una página pesada carga lento y les "
        "gasta megas." + _pesados(d),
        "Comprime las imágenes (formato WebP) y evita videos que se reproducen solos.",
    )  # fmt: skip


def revisar_velocidad(d: DatosNavegador | None) -> list[Hallazgo]:
    return [_revisar_carga(d), _revisar_peso(d)]
