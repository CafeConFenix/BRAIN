# Registro de cambios

## [0.2.8] - 30-12-2026

### Estabilización

- Bloqueos de persistencia compartidos por ruta entre todas las instancias de DataManager.
- Operaciones de lectura-modificación-escritura protegidas en secciones y tarifas.
- Preferencias de escritorio y configuración de Home Assistant guardadas mediante escritura atómica centralizada.
- Los errores al guardar preferencias ya no se ocultan.
- La personalidad se busca dentro de BRAIN_DATA, también cuando se usa una carpeta de datos personalizada.
- Nueva prueba automatizada de concurrencia entre varias instancias.
- Se retiran del código fuente los lanzadores BAT y las notas antiguas de la serie 2.x.

### Validación pendiente

- Suite completa en Windows y Linux.
- Instalación, actualización, copias de seguridad y restauración en Windows real.
- Pruebas con dispositivos Tuya/Smart Life y Home Assistant reales.
- Auditoría del resto de escrituras directas y operaciones entre módulos.
