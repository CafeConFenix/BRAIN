# Changelog

## [0.2.8] - 2026-12-30

### Estabilización

- La persistencia JSON utiliza bloqueos compartidos por ruta canónica entre instancias de DataManager.
- Las actualizaciones de secciones y los cambios de tarifa protegen el ciclo completo de lectura-modificación-escritura.
- Los ajustes de escritorio y la configuración de Home Assistant pasan por el escritor atómico central.
- Los errores de escritura de preferencias ya no se descartan silenciosamente.
- La ruta de personalidad sigue BRAIN_DATA, también cuando se configura una carpeta de datos externa.
- Se incorpora una prueba de concurrencia entre varias instancias de persistencia.
- Se retiran del árbol del proyecto los lanzadores BAT y las notas de publicación de la serie 2.x; los comandos de mantenimiento siguen disponibles desde Python y la configuración disponible en la interfaz.

### Pendiente de validación antes de considerar esta versión estable

- Ejecutar la suite completa en Windows y Linux mediante GitHub Actions.
- Validar instalación limpia, actualización, copia de seguridad y restauración en Windows real.
- Probar Tuya/Smart Life y Home Assistant contra dispositivos reales; esta validación requiere el hardware y la red del usuario.
- Revisar y migrar las restantes escrituras directas identificadas en integraciones y módulos.
