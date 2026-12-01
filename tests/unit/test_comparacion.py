from datetime import datetime

import pytest

from chequeo_web.comparacion import Anterior, comparar
from chequeo_web.modelos import Auditoria, Categoria, Estado, Hallazgo

C = Categoria.CONTACTO
ANTES = datetime(2026, 11, 1, 10, 0)


def _auditoria(*hallazgos: Hallazgo) -> Auditoria:
    return Auditoria("https://n.pe/", "https://n.pe/", "Negocio", list(hallazgos))


def _h(codigo: str, estado: Estado, puntos: float = 0, maximo: float = 10) -> Hallazgo:
    return Hallazgo(codigo, C, estado, puntos, maximo, f"{codigo} {estado.value}")


# Tabla de decisión: estado antes × estado ahora → resuelto / nuevo / nada.
@pytest.mark.parametrize(
    "antes, ahora, resuelto, nuevo, nueva_falla",
    [
        ("falla", Estado.OK, True, False, False),
        ("aviso", Estado.OK, True, False, False),
        ("ok", Estado.FALLA, False, True, True),
        ("ok", Estado.AVISO, False, True, False),
        ("aviso", Estado.FALLA, False, True, True),  # empeoró
        ("falla", Estado.AVISO, False, False, False),  # mejoró algo, pero sigue mal
        ("ok", Estado.OK, False, False, False),
        ("omitido", Estado.FALLA, False, False, False),  # sin dato previo comparable
        ("falla", Estado.OMITIDO, False, False, False),
        (None, Estado.FALLA, False, False, False),  # revisión que no existía
    ],
)
def test_tabla_de_decision(antes, ahora, resuelto, nuevo, nueva_falla):
    puntos = 10 if ahora is Estado.OK else 0
    estados = {} if antes is None else {"x": antes}
    c = comparar(Anterior(ANTES, 50, estados), _auditoria(_h("x", ahora, puntos)))
    assert bool(c.resueltos) is resuelto
    assert bool(c.nuevos) is nuevo
    assert (c.nuevas_fallas > 0) is nueva_falla


@pytest.mark.parametrize(
    "anterior, actual, alerta",
    [(80, 76, False), (80, 75, True), (80, 90, False), (None, 50, False)],
)
def test_alerta_por_caida_de_5_puntos_o_mas(anterior, actual, alerta):
    a = _auditoria(_h("x", Estado.OK, actual, 100))
    c = comparar(Anterior(ANTES, anterior, {"x": "ok"}), a)
    assert c.alerta is alerta


def test_alerta_por_falla_nueva_aunque_suba_el_puntaje():
    a = _auditoria(_h("x", Estado.FALLA, 0, 1), _h("y", Estado.OK, 99, 99))
    c = comparar(Anterior(ANTES, 50, {"x": "ok", "y": "falla"}), a)
    assert c.diferencia == 49
    assert c.alerta
