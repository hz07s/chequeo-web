# Roadmap

Lo que falta en Chequeo Web, por prioridad. Actualizado el 30 de noviembre de 2026.

## Hecho
- [x] Auditoría de una página con puntaje de 0 a 100 en 6 áreas (seguridad, contacto, celular, velocidad, Google y redes, enlaces)
- [x] Reporte PDF en lenguaje no técnico, con capturas en celular y computadora
- [x] Historial en SQLite con vistas analíticas y exportación a CSV
- [x] Modo `lote` para auditar muchos sitios desde un CSV
- [x] Modo `monitorear`: comparación con el chequeo anterior y alertas (sitio caído, caída de 5 puntos o falla nueva)
- [x] 140 pruebas (unitarias, integración con sitios locales con defectos sembrados y Chrome real) y CI en GitHub Actions

## Próximo: estudio «Estado web de los negocios de Arequipa»
- [ ] Armar la lista de 100–200 negocios con web propia (desde Google Maps), con rubro y distrito
- [ ] Correr `chequeo-web lote negocios.csv --solo-datos` y `chequeo-web exportar`
- [ ] Dashboard en Power BI: % sin WhatsApp, rubro más lento, puntaje por distrito, WhatsApp sin el 51, peso vs. tiempo de carga
- [ ] Publicar solo resultados agregados (nunca un ranking con nombres de negocios)

## Monitoreo de clientes
- [ ] Crear `data/clientes.csv` con el primer cliente
- [ ] Registrar `scripts/monitoreo-mensual.ps1` en el Programador de tareas de Windows (con la PC encendida a esa hora)

## Mejoras técnicas
- [ ] Capturas del reporte en el README e insignia del CI
- [ ] Auditar más páginas que la principal (menú, contacto)
- [ ] Simular datos móviles lentos (limitar la red con CDP) para un tiempo de carga más realista
- [ ] Gráfico del puntaje mes a mes en el reporte de monitoreo
- [ ] Revisar la ficha de Google Business (API de Google Places)
- [ ] Ejecutar Lighthouse de forma opcional cuando esté instalado
