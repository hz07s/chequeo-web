"""Chequeo Web: auditoría automática de la web de un negocio local."""

__version__ = "0.1.0"


def main() -> None:
    from chequeo_web.cli import main as _main

    _main()
