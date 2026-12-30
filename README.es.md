# BRAIN

**Asistente privado de inteligencia artificial local para tu hogar.** Gestiona despensa, compras, recetas, energía solar, agenda y domótica desde tu propio ordenador. Funciona desde el primer momento con su propia IA incorporada, o con Ollama si ya lo tienes instalado.

[Documentación principal en inglés](README.md) · [Registro de cambios](CHANGELOG.md) · [Guía de domótica](docs/es/SMART_HOME_GUIDE.md)

## Qué ofrece

- IA local con selección de modelos y uso de herramientas: BRAIN incluye su propio motor (basado en [llama.cpp](https://github.com/ggml-org/llama.cpp)), sin instalar nada aparte. Analiza tu PC (RAM, disco) y recomienda uno de tres niveles: lenta pero completa (~7B), intermedia (~3.8B, Phi-4-mini) o rápida pero peor (~1.5B), con una explicación de por qué. Si ya tienes [Ollama](https://ollama.com), BRAIN lo detecta y lo usa en su lugar (modelos más grandes y mejores si tu PC lo permite). Se puede forzar uno u otro con la variable `BRAIN_AI_ENGINE` (`auto`, `ollama` o `local`).
- Despensa, recetas, lista de la compra y gastos domésticos.
- Integración opcional con [Home Assistant](https://www.home-assistant.io) para luces, interruptores, persianas, climatización y escenas. BRAIN habla solo con Home Assistant, no con cada marca por separado — es el propio descubrimiento automático de Home Assistant el que encuentra los dispositivos de tu red (Philips Hue, Tuya/Smart Life, Shelly, Chromecast, Sonos, Zigbee/Z-Wave y muchos más), igual que haría un asistente como Alexa; lo que expongas ahí aparece en BRAIN sin configuración aparte.
- ¿Sin Home Assistant? Para enchufes y bombillas **Tuya/Smart Life** en concreto, BRAIN también puede vincular directamente tu cuenta de la app Tuya/Smart Life (en Ajustes, escaneando un código QR con el móvil — sin proyecto de desarrollador, sin Access ID/Secret) y controlarlos después directamente por la red local, sin pasar por ningún servidor en la nube. Aparecen en el mismo panel y en los mismos comandos que los de Home Assistant, uno junto al otro.
- Seguimiento de energía solar cuando hay sensores compatibles.
- Agenda, recordatorios, hábitos, tareas y memoria.
- Interfaz web adaptable y datos almacenados localmente.
- BRAIN funciona solo en este PC por ahora; el acceso remoto desde el móvil se añadirá más adelante.

BRAIN no controla cerraduras, puertas de garaje ni alarmas.

## Instalación en Windows

1. Descarga el repositorio como ZIP y descomprímelo.
2. Descarga y ejecuta el instalador gráfico `instalbrain (0.2.8).exe` desde el release de GitHub. Incluye Python y prepara los componentes opcionales.
3. Abre BRAIN desde el acceso directo creado.

La creación del instalador es una tarea de desarrollo que se ejecuta mediante GitHub Actions; no necesitas compilarlo ni utilizar scripts BAT.

**Versión actual:** BRAIN `0.2.8` es una versión de desarrollo (*pre-release*), no una versión estable. Descarga el instalador desde [GitHub Releases](https://github.com/CafeConFenix/BRAIN/releases). Para ejecutar desde el código fuente necesitas Python 3.12 o posterior y puedes iniciar la interfaz con `python main.py --desktop`.

## Linux y macOS

El núcleo funciona con Python y la biblioteca estándar. La interfaz se abre en el navegador; el icono de bandeja y el instalador gráfico son específicos de Windows. Las acciones de diagnóstico, selección de modelos y cierre están en Ajustes.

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

- Python 3.12 o posterior.
- Para las funciones de IA: nada más, BRAIN descarga su propio modelo la primera vez que arranca; o Ollama con un modelo compatible, si prefieres usarlo.
- Home Assistant es opcional.
- Como orientación, un modelo 4B puede funcionar con 8 GB de RAM; los modelos mayores necesitan más recursos.

El núcleo no requiere paquetes adicionales de pip.

## Herramientas y pruebas

BRAIN incluye 105 herramientas para despensa, compras, recetas, domótica, energía, avisos, automatizaciones, salud, electrodomésticos, calendario, memoria, documentos y sistema.

La última ejecución de CI consultada ejecutó 523 tests: 511 pasaron y 12 se omitieron. Los trabajos de Ubuntu y Windows finalizaron correctamente con Python 3.10 y 3.12. Esto no sustituye una prueba manual del instalador en un equipo Windows real, ni el nuevo vínculo directo con Tuya/Smart Life (v2.8.0) una prueba contra una cuenta o un dispositivo real — ver las "Limitaciones conocidas" de esa entrada del registro de cambios.

Para ejecutar las pruebas:

```bash
python -m unittest discover -s tests -t .
```

## Privacidad y seguridad

- La IA se ejecuta siempre en local: con el motor propio de BRAIN, o con Ollama si lo tienes instalado. Ningún dato ni conversación sale del PC.
- El servidor escucha en 127.0.0.1 por defecto.
- BRAIN escucha solo en el ordenador local en esta versión.
- Si conectas Home Assistant, los estados y las órdenes de los dispositivos pasan por él.
- No se permite controlar cerraduras, puertas de garaje ni alarmas.

## Documentación y soporte

- [Guía de Windows](docs/es/WINDOWS_GUIDE.md)
- [Guía de domótica](docs/es/SMART_HOME_GUIDE.md)
- [Registro de cambios](CHANGELOG.md)
- [Issues](https://github.com/CafeConFenix/BRAIN/issues)
- [Pull Requests](https://github.com/CafeConFenix/BRAIN/pulls)

---

**BRAIN — IA local, datos bajo tu control.**
