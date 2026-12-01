import os
from collections.abc import Iterator
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


class _SinRegistro(SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:  # silencia el log de cada petición
        pass


@pytest.fixture(scope="session")
def servidor() -> Iterator[str]:
    """Sirve tests/fixtures en un puerto libre: sitios controlados, sin depender de internet."""
    manejador = partial(_SinRegistro, directory=str(FIXTURES))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), manejador)
    hilo = Thread(target=httpd.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if os.environ.get("SIN_NAVEGADOR") == "1":
        saltar = pytest.mark.skip(reason="SIN_NAVEGADOR=1")
        for item in items:
            if "navegador" in item.keywords:
                item.add_marker(saltar)
