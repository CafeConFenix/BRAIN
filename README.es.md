# BRAIN

**Asistente privado de inteligencia artificial local para tu hogar.** Gestiona despensa, compras, recetas, energía solar, agenda y domótica desde tu propio ordenador con Ollama.

[Documentación principal en inglés](README.md) · [Registro de cambios](CHANGELOG.md) · [Acceso remoto](docs/es/REMOTE_ACCESS.md) · [Guía de domótica](docs/es/SMART_HOME_GUIDE.md)

## Qué ofrece

- IA local mediante [Ollama](https://ollama.com), con selección de modelos y uso de herramientas.
- Despensa, recetas, lista de la compra y gastos domésticos.
- Integración opcional con [Home Assistant](https://www.home-assistant.io) para luces, interruptores, persianas, climatización y escenas.
- Seguimiento de energía solar cuando hay sensores compatibles.
- Agenda, recordatorios, hábitos, tareas y memoria.
- Interfaz web adaptable y datos almacenados localmente.
- Acceso remoto opcional mediante Tailscale, HTTPS y contraseña.

BRAIN no controla cerraduras, puertas de garaje ni alarmas.

## Instalación en Windows

1. Descarga el repositorio como ZIP y descomprímelo.
2. Ejecuta INSTALAR.bat para preparar Python, Ollama y un modelo compatible.
3. Abre BRAIN desde el acceso directo creado.

También puedes ejecutar CREAR_SETUP.bat para construir un instalador gráfico. Esa compilación debe hacerse en Windows con Inno Setup instalado.

**Versión actual:** ya está disponible el [instalador de Windows BRAIN v2.1.0 en GitHub Releases](https://github.com/CafeConFenix/BRAIN/releases/tag/v2.1.0). CI ha compilado y publicado el ejecutable y ha superado la suite automatizada de pruebas. Aún no se ha realizado una prueba manual del instalador en un PC Windows independiente. Si prefieres instalar desde el código fuente, descarga el ZIP del repositorio, descomprímelo y ejecuta `INSTALAR.bat`.

## Linux y macOS

El núcleo funciona con Python y la biblioteca estándar. La ventana de escritorio, el icono de bandeja y los instaladores BAT son específicos de Windows.

### Con Python

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen3:4b
git clone https://github.com/CafeConFenix/BRAIN.git
cd BRAIN
python3 main.py --web --no-browser
```

Abre http://127.0.0.1:8765.

### Con Docker Compose

```bash
git clone https://github.com/CafeConFenix/BRAIN.git
cd BRAIN
docker compose up -d
docker compose exec ollama ollama pull qwen3:4b
```

Abre http://localhost:8765. Docker conserva los datos de BRAIN y los modelos de Ollama en volúmenes.

## Requisitos

- Python 3.9 o posterior.
- Ollama y un modelo compatible para las funciones de IA.
- Home Assistant y Tailscale son opcionales.
- Como orientación, un modelo 4B puede funcionar con 8 GB de RAM; los modelos mayores necesitan más recursos.

El núcleo no requiere paquetes adicionales de pip.

## Herramientas y pruebas

BRAIN incluye 105 herramientas para despensa, compras, recetas, domótica, energía, avisos, automatizaciones, salud, electrodomésticos, calendario, memoria, documentos y sistema.

La última ejecución de CI consultada ejecutó 442 tests: 432 pasaron y 10 se omitieron. Los trabajos de Ubuntu y Windows finalizaron correctamente con Python 3.10 y 3.12. Esto no sustituye una prueba manual del instalador en un equipo Windows real.

Para ejecutar las pruebas:

```bash
python -m unittest discover -s tests -t .
```

## Privacidad y seguridad

- La IA se ejecuta localmente con Ollama.
- El servidor escucha en 127.0.0.1 por defecto.
- El acceso remoto requiere contraseña y se recomienda utilizar Tailscale.
- Las sesiones están firmadas y caducan.
- No se permite controlar cerraduras, puertas de garaje ni alarmas.

Consulta la [guía de acceso remoto en español](docs/es/REMOTE_ACCESS.md) antes de habilitar el acceso remoto.

## Documentación y soporte

- [Guía de Windows](docs/es/WINDOWS_GUIDE.md)
- [Acceso remoto](docs/es/REMOTE_ACCESS.md)
- [Guía de domótica](docs/es/SMART_HOME_GUIDE.md)
- [Registro de cambios](CHANGELOG.md)
- [Issues](https://github.com/CafeConFenix/BRAIN/issues)
- [Pull Requests](https://github.com/CafeConFenix/BRAIN/pulls)

---

**BRAIN — IA local, datos bajo tu control.**
