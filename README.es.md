# BRAIN

**Asistente privado de inteligencia artificial local para tu hogar.** Gestiona despensa, compras, recetas, energía solar, agenda y domótica desde tu propio ordenador. Funciona desde el primer momento con su propia IA incorporada, o con Ollama si ya lo tienes instalado.

[Documentación principal en inglés](README.md) · [Registro de cambios](CHANGELOG.md) · [Conectar Smart Life](docs/es/SMART_LIFE_SETUP.md) · [Guía de domótica](docs/es/SMART_HOME_GUIDE.md)

## Qué ofrece

- IA local con selección de modelos y uso de herramientas: BRAIN incluye su propio motor (basado en [llama.cpp](https://github.com/ggml-org/llama.cpp)), sin instalar nada aparte. Analiza tu PC (RAM, disco) y recomienda uno de tres niveles: lenta pero completa (~7B), intermedia (~3.8B, Phi-4-mini) o rápida pero peor (~1.5B), con una explicación de por qué. Si ya tienes [Ollama](https://ollama.com), BRAIN lo detecta y lo usa en su lugar (modelos más grandes y mejores si tu PC lo permite). Se puede forzar uno u otro con la variable `BRAIN_AI_ENGINE` (`auto`, `ollama` o `local`).
- Despensa, recetas, lista de la compra y gastos domésticos.
- Integración opcional con [Home Assistant](https://www.home-assistant.io) para luces, interruptores, persianas, climatización y escenas.
- Integración de luces Smart Life mediante Tuya Cloud; los estados y las órdenes pasan por los servidores de Tuya.
- Seguimiento de energía solar cuando hay sensores compatibles.
- Agenda, recordatorios, hábitos, tareas y memoria.
- Interfaz web adaptable y datos almacenados localmente.
- BRAIN funciona solo en este PC por ahora; el acceso remoto desde el móvil se añadirá más adelante.

BRAIN no controla cerraduras, puertas de garaje ni alarmas.

## Instalación en Windows

1. Descarga el repositorio como ZIP y descomprímelo.
2. Ejecuta INSTALAR.bat para preparar Python, Ollama y un modelo compatible.
3. Abre BRAIN desde el acceso directo creado.

También puedes ejecutar CREAR_SETUP.bat para construir un instalador gráfico. Esa compilación debe hacerse en Windows con Inno Setup instalado.

**Versión actual:** el [release v2.6.0](https://github.com/CafeConFenix/BRAIN/releases) aparecerá cuando su flujo de GitHub Actions pase las pruebas de Windows y compile el instalador. Si prefieres instalar desde el código fuente, descarga el ZIP del repositorio, descomprímelo y ejecuta `INSTALAR.bat`.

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
- Para las funciones de IA: nada más, BRAIN descarga su propio modelo la primera vez que arranca; o Ollama con un modelo compatible, si prefieres usarlo.
- Home Assistant y Tuya Cloud son opcionales.
- Como orientación, un modelo 4B puede funcionar con 8 GB de RAM; los modelos mayores necesitan más recursos.

El núcleo no requiere paquetes adicionales de pip.

## Herramientas y pruebas

BRAIN incluye 105 herramientas para despensa, compras, recetas, domótica, energía, avisos, automatizaciones, salud, electrodomésticos, calendario, memoria, documentos y sistema.

La última ejecución de CI consultada ejecutó 451 tests: 441 pasaron y 10 se omitieron. Los trabajos de Ubuntu y Windows finalizaron correctamente con Python 3.10 y 3.12. Esto no sustituye una prueba manual del instalador en un equipo Windows real.

Para ejecutar las pruebas:

```bash
python -m unittest discover -s tests -t .
```

## Privacidad y seguridad

- La IA se ejecuta siempre en local: con el motor propio de BRAIN, o con Ollama si lo tienes instalado. Ningún dato ni conversación sale del PC.
- El servidor escucha en 127.0.0.1 por defecto.
- BRAIN escucha solo en el ordenador local en esta versión.
- Si conectas Smart Life, los estados y las órdenes de los dispositivos pasan por Tuya Cloud.
- No se permite controlar cerraduras, puertas de garaje ni alarmas.

Consulta la [guía de conexión con Smart Life](docs/es/SMART_LIFE_SETUP.md) para vincular las luces Tuya.

## Documentación y soporte

- [Guía de Windows](docs/es/WINDOWS_GUIDE.md)
- [Conexión con Smart Life / Tuya](docs/es/SMART_LIFE_SETUP.md)
- [Guía de domótica](docs/es/SMART_HOME_GUIDE.md)
- [Registro de cambios](CHANGELOG.md)
- [Issues](https://github.com/CafeConFenix/BRAIN/issues)
- [Pull Requests](https://github.com/CafeConFenix/BRAIN/pulls)

---

**BRAIN — IA local, datos bajo tu control.**
