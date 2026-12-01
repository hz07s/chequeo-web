# chequeo-web

Herramienta CLI que audita la web de un negocio local y genera un reporte PDF (puntaje 0-100, lenguaje no técnico). Sirve como embudo de clientes para Vitrina (`D:\Proyectos\vitrina`) y como proyecto de portafolio QA + datos.

## Stack
- Python 3.13 con uv. Selenium 4 (Chrome headless; Selenium Manager resuelve el driver), requests, BeautifulSoup, Jinja2, SQLite.
- El PDF lo imprime Chrome (`driver.print_page`): no agregar WeasyPrint ni otras dependencias de PDF.

## Comandos
- Instalar: `uv sync`
- Ejecutar: `uv run chequeo-web auditar <url> --negocio "..."` (también `lote`, `monitorear`, `historial`, `exportar`)
- Pruebas: `uv run python -m pytest`. En esta PC, Windows bloquea `pytest.exe` (Control de aplicaciones), así que no se usa `uv run pytest`. Sin Chrome: `$env:SIN_NAVEGADOR="1"`. Para ver el navegador: `$env:HEADLESS="0"`.
- Lint: `uv run ruff check .` y `uv run ruff format .`

## Estructura
- `src/chequeo_web/revisiones/`: una función pura por área, que devuelve `Hallazgo`s. Los puntos máximos suman 100 (ver el docstring de `revisiones/__init__.py`). Si cambias un máximo, conserva la suma.
- `navegador.py`: Selenium (medidas en celular, registro de red, capturas y PDF). `pagina.py`: descarga con requests.
- `auditoria.py`: orquesta todo; `evaluar()` se prueba sin red.
- `comparacion.py`: diferencia con el chequeo anterior y regla de alerta (monitoreo). `db.ultima_auditoria()` se llama ANTES de guardar la auditoría nueva.
- `db.py` + `esquema.sql`: historial en SQLite con vistas para el estudio de datos.
- `plantillas/reporte.html.j2`: el reporte.

## Convenciones
- Los textos de los hallazgos van dirigidos al dueño del negocio: `titulo` = qué encontramos, `detalle` = por qué le cuesta clientes, `recomendacion` = qué hacer. Sin jerga técnica (o explicada).
- Lo que no se pudo medir es `Estado.OMITIDO`, nunca falla.
- Sin `time.sleep` ni esperas implícitas: solo `WebDriverWait`.
- Cada revisión nueva lleva pruebas unitarias con valores límite y, si aplica, un defecto sembrado en `tests/fixtures/`.
- Los comportamientos inesperados que se descubran al probar se documentan en `docs/decisiones.md`.
- No auditar sitios reales de terceros desde Claude sin que el usuario lo pida: para validar, usar los sitios de `tests/fixtures/` servidos en local.
- `reportes/` y `data/` tienen datos de negocios reales: nunca se suben al repo.
- Código y mensajes en español; commits en inglés con el correo noreply (ya configurado en el repo). Sin atribución a Claude.

## Objetivo de aprendizaje
El usuario debe poder defender cada decisión en una entrevista QA o de datos: explica el porqué.

## Negocio
Embudo y precios en `docs/oferta.md` (solo local, en .gitignore; chequeo gratis → arreglo puntual → plan de monitoreo). Clientes en `data/clientes.csv`, que no se sube al repo.
