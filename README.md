# Chequeo Web

Audita automáticamente la página web de un negocio local y genera un **reporte PDF con un puntaje de 0 a 100** escrito para el dueño, no para un programador: qué encontramos, por qué le cuesta clientes y qué hacer.

```text
$ chequeo-web auditar www.negocio.pe --negocio "Panadería Sol"

Panadería Sol  ·  https://www.negocio.pe/
Puntaje: 56/100 (Necesita mejoras)

  [ok]    Seguridad       Tu página tiene candado de seguridad
  [falla] Contacto        No hay un botón de WhatsApp
  [falla] Celular         El 64% del texto es demasiado pequeño para leerlo en el celular
  [falla] Velocidad       Abrir la página consume 55.0 MB de datos
  ...
Reporte: reportes/panaderia-sol-20261130.pdf
```

## Qué revisa

| Área | Puntos | Revisiones |
|---|---:|---|
| Seguridad | 15 | Candado HTTPS y certificado válido; redirección de http a https |
| Contacto | 25 | Botón de WhatsApp y número bien escrito (con el 51); teléfono que se puede tocar para llamar; mapa o dirección |
| Celular | 20 | Etiqueta viewport; desborde lateral; texto menor a 12 px (Chrome emulando un celular de 390 px) |
| Velocidad | 15 | Tiempo de carga (Navigation Timing) y megas descargados (registro de red de Chrome), con los archivos más pesados |
| Google y redes | 15 | Título, descripción, H1, vista previa al compartir por WhatsApp (Open Graph), texto alternativo, idioma |
| Enlaces | 10 | Hasta 40 enlaces comprobados en paralelo; las redes que bloquean robots (403, 429, 999) no cuentan como rotas |

Lo que no se pudo medir queda **omitido** y no suma ni resta: el puntaje se calcula sobre lo medido.

## Requisitos

- Python 3.13+ con [uv](https://docs.astral.sh/uv/)
- Google Chrome (Selenium Manager descarga el driver solo). Sin Chrome funciona con `--sin-navegador`, pero sin las revisiones de celular y velocidad ni el PDF (genera HTML).

## Uso

```powershell
uv sync

# Una página
uv run chequeo-web auditar www.negocio.pe --negocio "Panadería Sol" --rubro panaderia --distrito Cayma

# Texto de contacto al final del reporte (o la variable CHEQUEO_CONTACTO)
uv run chequeo-web auditar www.negocio.pe --contacto "Escríbenos al WhatsApp 9XX XXX XXX."

# Muchas páginas desde un CSV (columnas: url, negocio, rubro, distrito)
uv run chequeo-web lote negocios.csv --solo-datos

# Monitoreo de clientes: reporte comparado con el chequeo anterior y alertas
# (código de salida 2 si un sitio se cayó, bajó 5 puntos o tiene una falla nueva)
uv run chequeo-web monitorear data/clientes.csv --alertas data/alertas.txt

# Historial y exportación a CSV (Excel / Power BI)
uv run chequeo-web historial
uv run chequeo-web exportar data/exportado
```

Si el sitio ya se había auditado, el reporte agrega **«Desde el chequeo anterior»**: el puntaje de antes y ahora, lo que mejoró y los problemas nuevos. `scripts/monitoreo-mensual.ps1` lo deja programado en el Programador de tareas de Windows.

Los reportes quedan en `reportes/` y el historial en `data/chequeo.db` (SQLite). Las dos carpetas están en `.gitignore`.

## Datos

Cada auditoría se guarda en SQLite (`src/chequeo_web/esquema.sql`):

- `auditoria`: una fila por sitio y fecha, con rubro, distrito y puntaje. Los sitios caídos también se guardan, con el error.
- `hallazgo`: una fila por revisión, con estado y puntos.
- `v_ultima_auditoria`: la auditoría más reciente de cada sitio (`ROW_NUMBER` por URL).
- `v_problemas_frecuentes`: el porcentaje de sitios con cada problema.

Con `lote` y `exportar` se arma el estudio *«Estado web de los negocios de Arequipa»* en Power BI.

## Pruebas

```powershell
uv run python -m pytest              # 140 pruebas (unitarias, integración y con Chrome)
$env:SIN_NAVEGADOR="1"; uv run python -m pytest   # sin abrir Chrome
uv run ruff check .; uv run ruff format --check .
```

- **Unitarias:** cada revisión es una función pura sobre el HTML, probada con particiones de equivalencia y valores límite (títulos de 9/10/65/66 caracteres, cargas de 3.0/3.01/6.0/6.01 s, números de WhatsApp de 9, 10, 11 y 12 dígitos…).
- **Integración:** un servidor HTTP local sirve sitios de prueba en `tests/fixtures/`: uno bueno, uno con 10 defectos sembrados y uno con desborde lateral. Así las pruebas no dependen de internet.
- **Monitoreo:** una tabla de decisión (estado antes × estado ahora) para la comparación, y una prueba de punta a punta donde el «cliente» edita su web entre dos chequeos y rompe su WhatsApp.
- **Con Chrome** (`@pytest.mark.navegador`): mediciones reales de celular, red y la generación del PDF.
- GitHub Actions corre todo en Linux con Chrome headless.

Las decisiones de diseño y lo que se descubrió al probar están en [docs/decisiones.md](docs/decisiones.md).
