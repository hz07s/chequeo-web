# Decisiones de diseño

## Selenium y no Playwright
El proyecto reutiliza lo aprendido en `qa-insights` (Selenium 4, esperas explícitas, Chrome headless). Además, el mismo Chrome sirve para tres cosas: emular el celular, leer el registro de red y **imprimir el PDF** (`driver.print_page`). Así no hace falta WeasyPrint, que en Windows exige instalar GTK.

## Revisiones como funciones puras
Cada revisión recibe la página ya descargada (y las medidas del navegador) y devuelve `Hallazgo`s. No hace peticiones por su cuenta: los enlaces se comprueban con una función inyectable. Por eso casi todo se prueba sin red y en milisegundos.

## Omitido ≠ falla
Si algo no se pudo medir (no hay Chrome, el WhatsApp usa un acortador, la página no tiene imágenes), el hallazgo queda `omitido` y sale del cálculo. Castigarlo sería injusto con el negocio; darlo por bueno, engañoso.

## Enlaces que «no se pueden verificar»
Instagram, LinkedIn y otros responden 403, 429 o 999 a cualquier cliente que no sea un navegador con sesión, aunque el perfil exista. Contarlos como rotos llenaría los reportes de falsos positivos, así que se clasifican aparte. Solo cuentan como rotos los 404, 410, 5xx y los errores de conexión.

## Hallazgo 1: Chrome móvil esconde el desborde si se mide mal
La primera versión medía el ancho de la pantalla con `window.innerWidth`. La prueba con un sitio de 1200 px de ancho fijo falló: `innerWidth` también daba 1200.

Causa: cuando el contenido es más ancho que la pantalla, Chrome móvil **aleja el zoom** hasta que todo cabe, e `innerWidth` mide el área visible después de ese zoom. El desborde nunca aparecía.

Solución: medir el **ancho de diseño**, `document.documentElement.clientWidth`, que no cambia con el zoom. Resultado con los sitios de prueba:

| Sitio | Ancho de diseño | Ancho del contenido |
|---|---:|---:|
| Con viewport, adaptable | 390 | 390 |
| Con viewport y una tabla de 900 px | 390 | 900 → desborde |
| Sin viewport | 980 (el valor por defecto de Chrome) | 1200 → desborde |

Las pruebas `test_chrome_detecta_desborde_lateral` y `test_sin_viewport_chrome_disena_a_980px` documentan este comportamiento.

## Hallazgo 2: el peso total no basta
En la primera auditoría real (el sitio de la UNSA) la página pesaba 55 MB. Parecía un error de medición, así que se desglosó el registro de red: una sola imagen PNG de portada pesaba 14 MB y otra 10 MB. El número era correcto, pero al dueño no le sirve saber «55 MB». Ahora el reporte nombra los archivos de más de 0,5 MB, que son los que hay que comprimir.

## Límites conocidos
- La velocidad se mide desde la conexión de quien corre la herramienta, sin limitar la red. Con datos móviles será más lenta, y el reporte lo advierte.
- Solo se audita la página principal.
- No revisa la ficha de Google Business: eso requiere la API de Google Places (pendiente).
