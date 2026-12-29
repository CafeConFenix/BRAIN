# Changelog

Todos los cambios relevantes de BRAIN se documentan en este archivo.

---

## [2.8.8] - 2026-12-30

### Arreglado

* **El acceso de Tuya por QR podía parecer bloqueado después de escanearlo.** Las consultas del navegador ahora se ejecutan una detrás de otra, el servidor impide que dos peticiones consuman el mismo QR simultáneamente y se muestra el código/mensaje original de Tuya mientras espera. En cuanto Tuya confirma, BRAIN guarda la cuenta y descarga casas/dispositivos en segundo plano, de modo que una lista lenta no bloquea la confirmación del QR; los fallos se muestran aparte sin pedir otro escaneo.
* **BRAIN podía no encontrar dispositivos Tuya o repetir escaneos largos.** Ahora utiliza directamente la IP guardada cuando el escaneo conjunto no oye un dispositivo y prueba las versiones locales compatibles sin iniciar otro escaneo de red. Así evita lanzar otro escaneo completo por cada dispositivo ausente.
* **El lanzador de Windows abría una ventana independiente sin pestañas.** La interfaz se abre ahora en el navegador habitual; el icono de bandeja puede volver a abrirla y, si BRAIN ya está ejecutándose, se reutiliza el servidor existente en lugar de arrancar una copia duplicada.


## [2.8.7] - 2026-12-29

### Arreglado

* **Varios mensajes de la aplicación apuntaban a archivos `.bat` que ya no existen, o al archivo equivocado.** `CONFIGURE_SMART_HOME.bat` y `CONFIGURE_ENERGY.bat` (nombres en inglés) se renombraron hace tiempo a `CONFIGURAR_DOMOTICA.bat` y `CONFIGURAR_ENERGIA.bat`, pero los mensajes mostrados cuando Home Assistant todavía no está conectado (en el panel «Dispositivos de la casa», en el panel «Energía ahora», y en cualquier error de domótica o energía que informe la IA de BRAIN) seguían nombrando los archivos antiguos, que ya no existen. Esos mensajes ahora señalan al asistente de Ajustes («Asistente: Home Assistant y energía») en vez de a un nombre de archivo, de modo que sigan siendo correctos aunque el archivo se vuelva a renombrar. Por separado, `main.py --diagnose` sugería instalar un modelo de IA mejor con un archivo llamado `UPGRADE_AI.bat`, que también se había renombrado hace tiempo a `MEJORAR_IA.bat` — solo la traducción al español tenía el nombre correcto; el mensaje en inglés ya coincide.

## [2.8.6] - 2026-12-29

### Arreglado

* **«Dispositivos de la casa» (y «Elegir dispositivos») podía quedarse para siempre en «Cargando dispositivos…» con Tuya/Smart Life vinculado.** Localizar un dispositivo es un escaneo de red UDP sin ningún límite de tiempo propio; en algunas redes (un cortafuegos que descarta la difusión en silencio, ningún dispositivo que responda…) podía simplemente no terminar nunca, y nada en BRAIN imponía un límite, así que la página esperaba indefinidamente sin mostrar jamás ningún error. `locate()`/`locate_all()` se rinden ahora a los 20 segundos (la propia ventana de escaneo de tinytuya es normalmente de 18s, así que esto no debería afectar a un escaneo que funciona) e informan de un error claro en vez de quedarse colgados; un segundo escaneo que tiene que esperar a uno ya en curso también se rinde a los 25 segundos en vez de esperar potencialmente para siempre. El motivo real de que un escaneo no termine (si esto sigue pasando) se escribe también ahora en `errors.log`.

### Limitaciones conocidas

* Esto no arregla el motivo de que un escaneo pueda quedarse colgado en primer lugar (lo más probable es que sea una condición de red/cortafuegos propia del ordenador donde pasa) - lo que hace es asegurar que ya no pueda congelar la página mientras se investiga esa causa de fondo. Si sigue agotando el tiempo, revisa `errors.log` justo después de que pase, y comprueba que los dispositivos Tuya/Smart Life están encendidos y en la misma red Wi-Fi que el ordenador donde corre BRAIN.

## [2.8.5] - 2026-12-29

### Arreglado

* **El arreglo de la v2.8.4 para el WinError 10048 no era suficiente: el mismo error podía seguir pasando entre dos peticiones distintas, no solo dentro de una misma lista de dispositivos.** El servidor web de BRAIN atiende cada petición en su propio hilo, así que una actualización del panel en segundo plano y una consulta de «Dispositivos de la casa» / «Elegir dispositivos» (o una orden enviada desde el panel) podían arrancar cada una su propio escaneo de red Tuya al mismo tiempo, chocando igualmente en los mismos puertos UDP fijos. Todos los escaneos de localización de dispositivos Tuya (`locate`/`locate_all`) se serializan ahora con un bloqueo, de forma que solo se ejecuta uno a la vez, venga de donde venga dentro de BRAIN.

## [2.8.4] - 2026-12-28

### Arreglado

* **Actualizar la lista de dispositivos Tuya/Smart Life podía fallar con "WinError 10048: solo se permite un uso de cada dirección de socket"**. El estado de cada dispositivo vinculado se leía con su propio escaneo de red UDP independiente (tinytuya escuchando difusiones en puertos fijos), uno detrás de otro; con dos o más dispositivos, un nuevo escaneo podía empezar antes de que Windows liberara del todo el socket del anterior. Ahora todos los dispositivos Tuya de una casa se localizan con un único escaneo por actualización, en vez de uno por dispositivo.

### Cambiado

* Si la ventana propia de BRAIN no se puede crear por cualquier motivo (y se recurre a abrir la página en el navegador normal), el motivo real se escribe ahora en el registro de errores (`errors.log`, ver `DIAGNOSTICO.bat`) en vez de descartarse en silencio - necesario para poder averiguar por qué pasa esto quien lo reporte.

## [2.8.3] - 2026-12-28

### Arreglado

* **La v2.8.2 seguía sin instalar de verdad `tinytuya`/`pyqrcode`.** El arreglo añadía el paso de pip correcto, pero fallaba en silencio siempre: `pyqrcode` no tiene wheel precompilada en PyPI, así que pip tiene que compilarla desde el código fuente, y su entorno de compilación aislado no incluye `setuptools` (ya no forma parte de la biblioteca estándar de Python) — el comando de instalación entero fallaba con `ModuleNotFoundError: No module named 'setuptools'`, y el aviso (no fatal, por eso pasaba desapercibido) era la única pista, tanto en el registro de compilación del instalador gráfico como en `INSTALAR.bat`. Ambos instalan ahora `setuptools`/`wheel` primero y compilan `pyqrcode` sin entorno aislado, así que la instalación ya funciona de verdad. Esta vez confirmado leyendo línea a línea el registro real de la compilación en GitHub Actions, no solo el código de salida.

## [2.8.2] - 2026-12-28

### Arreglado

* **El arreglo de la v2.8.1 no llegaba al instalador gráfico** (`instalbrain (versión).exe`, el que construye `CREAR_SETUP.bat`/`crear_setup.ps1`). Ese instalador tiene su propio camino de código, separado del de `INSTALAR.bat`: incluye su propio Python portable, y su asistente seguía ofreciendo una tarea "Install Ollama (needed for the artificial intelligence)" — incorrecta, porque el motor de IA incorporado de BRAIN no necesita Ollama para nada — y nunca instalaba `pywebview`/`tinytuya`/`pyqrcode` en ese Python portable (no tiene acceso a internet ni a pip durante la instalación para hacerlo). Arreglado: `crear_setup.ps1` ahora prepara pip e instala esos tres paquetes dentro del Python portable mientras construye el instalador, así que ya van incluidos dentro del `.exe`; la tarea de Ollama del asistente ahora se etiqueta correctamente como opcional y no viene marcada por defecto.

## [2.8.1] - 2026-12-28

### Arreglado

* **El instalador y `--upgrade-model` exigían tener Ollama aunque BRAIN tiene su propio motor de IA incorporado desde la v2.6.0.** `INSTALAR.bat` intentaba instalar Ollama y se detenía con un error si no lo conseguía, y `main.py --upgrade-model` (lo que llama el instalador para elegir y descargar un modelo) fallaba o decía erróneamente "Ollama no encontrado" cuando el motor activo era en realidad el propio de BRAIN. Ambos funcionan ahora correctamente en los dos casos: si ya tienes Ollama, no cambia nada; si no lo tienes, BRAIN mide el ordenador, elige un modelo de su propio catálogo y descarga su propio binario y ese modelo, sin necesidad de ningún programa aparte y sin que el instalador falle. `main.py --diagnose` también informa ya correctamente de cuál sea el motor activo, en vez de llamarlo siempre "Ollama".
* **El instalador nunca instalaba `tinytuya`/`pyqrcode`**, los dos paquetes que necesita la integración directa de Tuya/Smart Life añadida en la v2.8.0. Una instalación recién hecha mostraba en Ajustes "paquete tinytuya no instalado (función Tuya no disponible)" incluso siendo nueva. `INSTALAR.bat` los instala ahora automáticamente, igual que ya hace con `pywebview`.

## [2.8.0] - 2026-12-27

### Añadido

* **Control local y directo de enchufes y bombillas Tuya / Smart Life — sin necesidad de Home Assistant.** Desde la v2.7.1, los dispositivos Tuya/Smart Life solo funcionaban a través de Home Assistant; algunos usuarios no tienen (ni quieren) un hub Home Assistant. BRAIN ahora puede hablar directamente con enchufes y bombillas Tuya/Smart Life por la red local, igual que haría un asistente de voz como Alexa: en Ajustes, introduce el User Code de tu **cuenta de la app** Tuya/Smart Life (la cuenta normal, no un proyecto de desarrollador), escanea con la app Tuya Smart o Smart Life el código QR que muestra BRAIN, y confirma en el móvil. BRAIN encuentra entonces los enchufes/bombillas vinculados en tu red y los controla directamente, sin más llamadas a los servidores de Tuya. Los dispositivos Tuya-local aparecen en el mismo panel y en los mismos comandos de voz/chat que los de Home Assistant, uno junto al otro — volver a conectar Home Assistant más adelante (o ya tenerlo) funciona exactamente igual que antes, no se sustituye nada.
* El vínculo de cuenta (una sola vez) usa la API no oficial de "device sharing" de Tuya para el login por QR — la misma que usa la integración oficial "Smart Life" de Home Assistant para su propio asistente de configuración — adaptada a partir del código real del paquete `tuya-device-sharing-sdk`. El control local (tras vincular) usa el paquete `tinytuya`, la implementación de referencia de facto del protocolo local de Tuya (versiones 3.1 a 3.5); el código QR se dibuja con `pyqrcode`. Son la segunda y la tercera dependencia de BRAIN fuera de la biblioteca estándar de Python (tras `pywebview`, añadida en la v2.6.0) — las tres son opcionales y están declaradas en `requirements.txt`: sin ellas, BRAIN funciona exactamente igual que antes, solo que sin esa función concreta.

### Limitaciones conocidas

* El login por QR para vincular la cuenta usa una API de Tuya **no oficial y sin documentar** (no su API de desarrollador documentada) — es la misma de la que depende la integración oficial de Home Assistant, pero Tuya podría cambiarla sin avisar y romper esto.
* Nada de este código nuevo se ha podido probar contra una cuenta o un dispositivo Tuya/Smart Life real desde este entorno (no hay salida de red hacia los servidores reales de Tuya, ni un dispositivo físico). Está construido y probado a partir del código fuente real y verificado de las librerías anteriores (leído directamente de los paquetes instalados mientras se hacía este trabajo), con la red y la criptografía simuladas en cada prueba — pero necesita de verdad verificación con una cuenta y dispositivos reales. Dos puntos concretos a vigilar: si la respuesta "todavía no confirmado" del sondeo del QR es realmente indistinguible de un fallo real (ahora mismo BRAIN simplemente sigue sondeando hasta 3 minutos en ambos casos), y las mayúsculas/minúsculas exactas de un par de campos JSON en el listado de dispositivos (gestionado de forma defensiva, pero sin verificar en vivo).
* La API de vinculación de cuenta no devuelve la versión del protocolo local de un dispositivo, así que BRAIN prueba las versiones 3.3, 3.1, 3.4 y 3.5 en ese orden la primera vez que habla con un dispositivo (igual que se documenta que hace la herramienta comunitaria `tuya-local-key` en la misma situación) y recuerda cuál respondió.

## [2.7.1] - 2026-12-26

### Arreglado

* **Importar una lista a la despensa o a la lista de la compra no hacía nada.** Los dos botones abrían el diálogo de importar con las palabras "despensa"/"compra", que no coincidían con las opciones reales del diálogo ("pantry"/"shopping" en el código); ese desajuste lanzaba un error de script antes de que el diálogo llegara siquiera a abrirse. Arreglado.

### Eliminado

* **Integración con Tuya / Smart Life.** Solo funcionaba a través de un proyecto de Tuya Cloud vinculado a la cuenta de la app Smart Life — una fricción de más para algo que no necesitaba ser una integración aparte. Home Assistant ya habla con Tuya/Smart Life (y con decenas de otras marcas) mediante su propio descubrimiento automático en la red local, igual que haría un asistente de voz como Alexa, así que BRAIN ahora solo habla con Home Assistant para los dispositivos domóticos. Nada cambia para quien ya usara Home Assistant. Se ha eliminado `SMART_LIFE_SETUP.md`; consulta `SMART_HOME_GUIDE.md` para conectar Home Assistant (y, a través de él, los dispositivos Tuya/Smart Life).

## [2.7.0] - 2026-12-26

### Añadido

* **La IA incorporada ahora usa tu tarjeta gráfica NVIDIA automáticamente, cuando ayuda.** En Windows, si detecta una tarjeta NVIDIA utilizable (con VRAM suficiente para el modelo elegido), BRAIN descarga la compilación CUDA de llama.cpp y traslada todo el modelo a la tarjeta en lugar de usar la CPU. llama.cpp no publica un binario CUDA oficial para Linux, y la compilación normal de macOS ya incluye Metal para Apple Silicon, así que ninguno de los dos necesitaba una descarga aparte. En cualquier otro caso — sin tarjeta NVIDIA, VRAM insuficiente, o si la compilación con GPU falla al arrancar por cualquier motivo — BRAIN recurre automáticamente a la compilación de CPU que ya usaba, así que sigue funcionando de todos modos, solo que más rápido cuando puede.
* Cada modelo incorporado ahora también registra cuánta VRAM necesita (además de cuánta RAM necesita), así que la misma lógica de recomendación que ya tenía en cuenta el hardware para la RAM ahora también razona sobre el ajuste con la GPU para la IA incorporada, no solo para Ollama.

### Limitaciones conocidas

* Esto no se ha podido probar con una tarjeta NVIDIA real durante el desarrollo (este entorno no tiene ninguna); está escrito según el formato de publicación documentado de llama.cpp y la batería completa de pruebas pasa con todo simulado, pero de verdad hace falta probarlo en un PC Windows con una tarjeta NVIDIA real. Si la compilación con GPU no funciona, BRAIN debería recurrir a la de CPU sin interrupciones — avisa de cualquier forma si ves algo raro.

## [2.6.1] - 2026-12-25

### Arreglado

* **La IA incorporada no podía descargar su motor ("No se encontró '...' en la última versión publicada de llama.cpp").** Desde la versión v1.0.0 de llama.cpp (noviembre de 2026), la "última versión" de GitHub es una etiqueta semántica estable (`v1.x.y`) que no trae ningún binario — solo un archivo `nightly-tag.txt` que apunta a la compilación numerada real (p. ej. `b12421`) que sí tiene los archivos descargables. BRAIN seguía construyendo el nombre del archivo a descargar directamente a partir de esa etiqueta `v1.x.y`, que nunca coincidía con ningún archivo real. Ahora sigue ese puntero hasta la compilación real primero, y recurre a usar la versión tal cual si en el futuro llama.cpp vuelve a adjuntar los binarios directamente.

## [2.6.0] - 2026-12-25

### Cambiado

* **BRAIN ya no se abre en Edge ni en Chrome.** Ahora se muestra en su propia ventana nativa mediante [`pywebview`](https://pywebview.flowrl.com/), que usa el motor web que ya trae el sistema operativo (WebView2 en Windows — viene con Windows 11 y con Windows 10 actualizado). No se lanza ningún proceso de navegador externo ni se crea ningún perfil de navegador aparte. `INSTALAR.bat` instala `pywebview` automáticamente (incluyendo preparar `pip` primero para la opción de Python portable, que no lo trae de serie); si en algún momento falta o no logra crear la ventana, BRAIN recurre a abrir tu navegador por defecto, así que nunca deja de arrancar.
* Es la primera dependencia de BRAIN fuera de la biblioteca estándar de Python, y una excepción deliberada y declarada a la regla de "solo biblioteca estándar" del núcleo — solo afecta a la ventana del escritorio, no al núcleo, que sigue sin dependencias.

### Limitaciones conocidas

* La nueva ventana con `pywebview` es un cambio en el ciclo de vida de una ventana gráfica de Windows que no se ha podido probar en una máquina Windows real durante el desarrollo (se ha construido y probado en un entorno Linux sin servidor gráfico). Está escrita según el comportamiento documentado de `pywebview` y la batería de pruebas automáticas pasa, pero todavía hace falta probarla de verdad en Windows — por favor, avisa si ves algo raro.

## [2.5.3] - 2026-12-24

### Cambiado

* **Mejor modelo "intermedia" para la IA incorporada.** Se sustituye Llama-3.2-3B por [Phi-4-mini](https://huggingface.co/microsoft/Phi-4-mini-instruct) (tamaño parecido, ~2.5 GB): tiene licencia MIT (la más permisiva de las comparadas) y Microsoft lo diseñó específicamente para razonamiento y llamadas a funciones, justo lo que necesita el protocolo de herramientas de BRAIN. Se comparó frente a las familias Qwen, Llama, Phi, Gemma y Mistral actuales; los niveles "completa" y "rápida" se quedan como estaban (Qwen2.5-7B y Qwen2.5-1.5B), que ya salían bien paradas en esa comparación. Se dejan fuera por ahora los lanzamientos de 2026 (Gemma 4, Qwen3.5, Mistral Small 3.2): no se pudo verificar con confianza su archivo GGUF exacto para descargar.

## [2.5.2] - 2026-12-23

### Arreglado

* **Explicación contradictoria de "elegido según tu tarjeta gráfica" en la IA incorporada.** La IA incorporada es solo CPU (v1), así que su catálogo no tiene ningún nivel pensado para GPU. En un PC con una tarjeta NVIDIA capaz, la lógica de recomendación probaba igualmente la ruta de GPU, no encontraba nada (correctamente, porque la IA incorporada aún no puede usar la VRAM), caía en silencio al peor nivel... y aun así decía que se había "elegido según tu tarjeta gráfica" — la explicación y la elección real se contradecían. Ahora razona a partir de la RAM siempre que el catálogo activo no tenga ningún nivel para GPU, sin importar cuánta VRAM se detecte.

## [2.5.1] - 2026-12-23

### Añadido

* **Tres niveles de modelo para la IA incorporada, elegidos para tu PC.** El selector de modelo del motor incorporado antes ofrecía dos modelos casi idénticos de ~2 GB sin explicación. Ahora mide tu RAM y el espacio libre en disco y recomienda uno de tres niveles reales: lenta pero completa (~7B), intermedia (~3B) o rápida pero peor (~1.5B) — la misma lógica basada en hardware que ya tenían los usuarios de Ollama — y muestra cuál se recomienda y por qué, en vez de una lista desnuda sin explicar.

## [2.5.0] - 2026-12-22

### Añadido

* **IA incorporada: ya no hace falta instalar nada aparte.** BRAIN ya no depende de tener Ollama instalado. La primera vez que necesita la IA y no hay ninguna configurada, descarga su propio motor (basado en [llama.cpp](https://github.com/ggml-org/llama.cpp)) y habla con él exactamente igual que antes hablaba con Ollama. Si Ollama ya está en marcha, BRAIN lo sigue prefiriendo automáticamente (modelos más grandes y mejores si el PC lo permite) — las instalaciones existentes no se ven afectadas. Se puede forzar uno u otro con el nuevo ajuste `BRAIN_AI_ENGINE` (`auto`, `ollama` o `local`).
* El selector de modelo de la interfaz web (modelo recomendado, catálogo, progreso de descarga) ahora funciona correctamente con cualquiera de las dos IAs, en vez de asumir que es Ollama.

### Cambiado

* El motor incorporado siempre responde a las llamadas a herramientas con el formato JSON-en-texto que ya usaba BRAIN, en vez de depender de que el modelo concreto soporte llamadas a herramientas de forma nativa; se pierde algo de eficiencia a cambio de más fiabilidad con modelos cualesquiera.
* La aplicación de escritorio ahora detiene el proceso del motor incorporado al cerrarse normalmente, además de la limpieza de seguridad que ya existía.

## [2.4.0] - 2026-12-21

### Añadido

* **Más personalidad.** La personalidad base de BRAIN ahora explica, con ejemplos concretos, cómo ser cercano y un poco ocurrente en el día a día (un comentario seco si otra vez falta la leche, una pulla cariñosa por una racha rota, celebrar un hito de ahorro) sin perder de vista que en temas serios (salud, seguridad, errores críticos, emergencias) el humor desaparece de inmediato.
* **Sugerencias proactivas.** BRAIN ahora detecta por su cuenta patrones de compra recurrentes: si sueles comprar algo cada cierto número de días y parece tocar otra vez (y no está ya en la lista ni en la despensa), te lo dice — en el resumen del día, en el nuevo panel "Sugerencias" del panel lateral, y si simplemente preguntas "¿tienes alguna sugerencia?". No se recopila ningún dato nuevo para esto: se calcula a partir del historial de compras que ya se guardaba.

### Arreglado

* **Concurrencia: los módulos que faltaban.** El bloqueo añadido en la 2.3.0 para la lista de la compra, la despensa/inventario y los gastos ahora cubre también electrodomésticos, automatizaciones, el calendario, las tareas del hogar, los hábitos, el módulo de memoria permanente, el menú semanal y los perfiles del hogar — cerrando el mismo tipo de carrera de cambios perdidos en el resto de los datos de BRAIN.

## [2.3.0] - 2026-12-18

### Arreglado

* **Concurrencia: cambios perdidos con peticiones simultáneas.** El servidor web atiende las peticiones en hilos separados, pero los datos de cada módulo se leían, modificaban y guardaban sin ningún bloqueo, así que dos ediciones casi simultáneas (por ejemplo, dos móviles añadiendo algo a la lista de la compra a la vez) podían sobrescribirse entre sí sin avisar. Ahora cada módulo serializa sus operaciones de lectura-modificación-escritura con un bloqueo propio; la lista de la compra, la despensa/inventario y los gastos (los módulos con más tráfico) ya lo usan, comprobado con una prueba de escrituras concurrentes y la batería completa de tests (403 tests, todos correctos).

### Cambiado

* `DataManager` ahora guarda en caché el contenido ya interpretado de cada archivo de módulo, según su fecha de modificación, para que las consultas frecuentes (por ejemplo, el resumen del panel que se actualiza periódicamente) no vuelvan a leer y analizar el mismo JSON sin cambios en cada petición.

## [2.2.0] - 2026-12-17

### Añadido

* Conexión con Smart Life / Tuya Cloud desde Ajustes, descubrimiento y control de encendido de luces compatibles; el brillo funciona cuando el dispositivo publica un datapoint compatible.

### Cambiado

* El acceso desde el móvil y otros ordenadores queda desactivado por ahora. BRAIN solo acepta solicitudes desde el ordenador donde se ejecuta; la interfaz adaptable sigue funcionando en local.
* Se añadieron instrucciones para crear el proyecto Tuya y vincular la cuenta de Smart Life.

---

## [2.1.0] - 2026-11-08

### Añadido

* **Soporte para Linux / macOS con Docker.** Un `Dockerfile` y un `docker-compose.yml` levantan BRAIN y Ollama como dos contenedores ya conectados entre sí, sin configuración manual (`docker compose up -d`). Ver la nueva sección "Instalar en Linux / macOS" del README.
* **Selector de modelo de IA.** En Ajustes ahora se ven todos los modelos de Ollama instalados, se puede cambiar entre ellos, y descargar y activar uno nuevo en segundo plano con barra de progreso — ya no te quedas atascado con un modelo lento sin forma de cambiarlo desde la interfaz.
* **Moneda configurable.** Los importes de gastos y energía ya se pueden mostrar en varias monedas del mundo, no solo en euros.
* Variable de entorno `BRAIN_HOST`: la dirección en la que escucha el servidor web (por defecto `127.0.0.1`, igual que siempre fuera de Docker). La imagen de Docker la pone en `0.0.0.0` para que el puerto publicado pueda llegar hasta ella.

### Arreglado

* Varios textos de la interfaz se quedaban en español sin importar el idioma elegido: el mensaje inicial del chat, "Conversación principal", las sugerencias de mensaje, la agenda de los próximos 14 días, y los avisos de peso, despensa y lista de la compra vacías.
* Cambiar el idioma de la interfaz a veces necesitaba dos clics para aplicarse.
* El panel de casa mostraba "turn_on"/"turn_off" sin traducir dentro de un texto por lo demás en español.
* `wav_to_audio()` necesitaba numpy solo para rechazar un audio no válido, lo que provocaba un fallo en vez de un error normal en cualquier máquina sin numpy instalado (incluida la integración continua).
* Se quitó una mención suelta a un archivo `.bat` del aviso de acceso remoto.

### Verificado

442 tests en verde; escaneo de idioma limpio; integración continua en verde en Ubuntu y Windows (Python 3.10 y 3.12).

---

## [2.0.0] - 2026-11-05

### Cambiado

* **Traducción completa al inglés.** Todo el código, comentarios, docstrings, identificadores, carpetas, scripts, flags de CLI, variables de entorno, nombres de herramientas y documentación están ahora en inglés. Los nombres españoles antiguos (flags como `--escritorio`, variables de entorno, nombres de herramientas) se conservan como alias obsoletos, y los datos antiguos en español se migran solos al primer arranque.
* **Interfaz bilingüe.** La web ahora tiene un selector de idioma (Ajustes → Idioma/Language) entre español e inglés, sincronizado entre dispositivos vía `/api/language`. El flag de CLI `--lang en|es` lo fija desde la línea de comandos.
* `docs/es/` guarda la traducción al español de la documentación (`README.es.md`, `ROADMAP.md`, `CHANGELOG.md`, `REMOTE_ACCESS.md`, `SMART_HOME_GUIDE.md`, `WINDOWS_GUIDE.md`); los equivalentes en inglés viven en la raíz del proyecto.
* `ACCESO_DESDE_EL_MOVIL.md` → `REMOTE_ACCESS.md`, `GUIA_DOMOTICA.md` → `SMART_HOME_GUIDE.md`, `INSTRUCCIONES_WINDOWS.md` → `WINDOWS_GUIDE.md`.
* `tests/language_scan.py`: nuevo test que escanea todo el repositorio y falla si encuentra texto en español fuera de los ficheros de traducción permitidos.

### Corregido

* `scripts/create_icons.py` apuntaba `DESKTOP` a la carpeta `brain/escritorio`, que ya no existe, en vez de `brain/desktop`.
* `instalador/brain.iss` hacía referencia a `brain\escritorio\brain.ico` (ruta del icono de escritorio) y excluía `datos\*` en vez de la carpeta real `data\*`; ambos estaban rotos en silencio.
* `scripts/instalar.ps1` tenía saltos de línea Unix (LF) en vez de los CRLF que PowerShell en Windows espera.

### Verificado

442 tests en verde (antes 393) y un escaneo de idioma limpio en todo el repositorio fuera de los datos de prueba.

---

## [1.0.6] - 2026-10-19

### Añadido

* **Presupuesto mensual con avisos.** Fija un total al mes (y límites por categoría) y BRAIN avisa una sola vez al llegar al 80 % y al 100 %. Barra de progreso en «Gastos del mes». Herramientas `fijar_presupuesto` y `ver_presupuesto`.
* **Caducidades de la despensa.** Cada producto puede llevar fecha de caducidad (pulsa «＋ caducidad» en la despensa o díselo a BRAIN). Aviso diario de lo que caduca en 3 días, franja amarilla en el panel y herramientas `ver_caducidades` y `poner_caducidad` para pedir recetas que lo aprovechen.
* **Menú semanal.** BRAIN guarda platos con ingredientes por día y apunta en la lista de la compra *solo lo que falta*. Panel «Menú de la semana» con botón «Comprar lo que falta». Herramientas `guardar_menu_semanal`, `ver_menu_semanal`, `comprar_lo_del_menu`.
* **Panel de hábitos con recordatorios.** Barra de progreso, racha, botón +1 y una hora opcional: si a esa hora aún no está cumplido, BRAIN avisa.
* **Tareas del hogar con turnos.** «Sacar la basura: Ana, Luis, Marta, cada 3 días». Al marcarla como hecha el turno pasa a la siguiente persona; también «Pasar» el turno. Aviso el día que toca a quien le corresponde.
* **Botones «Salgo de casa» y «Buenas noches».** Primero muestran lo que está encendido y lo pendiente (tareas de hoy o agenda de mañana); solo se apaga lo que marques y confirmes.
* **Coste de la luz en euros** (tarifa, horas baratas, ahorro de las placas y comparación con el mes pasado) con panel propio y botón «Tarifa».
* **Búsqueda global** (lupa de arriba o Ctrl+K): despensa, compra, agenda, gastos, tareas, aparatos, recuerdos y manuales a la vez.
* **Subir manuales y PDF desde la interfaz.** Los PDF con texto se convierten para poder buscar dentro (sin instalar nada). Los escaneados se rechazan con un mensaje claro.
* **Varias personas.** Hábitos y tareas del hogar pueden ser de una persona o de todos; selector en el panel de hábitos.
* **Copia de seguridad en un segundo sitio** (USB, OneDrive, otra carpeta): cada copia diaria se duplica allí y se puede recuperar con un clic (se valida antes de traerla).
* **Instalador gráfico `instalbrain (versión).exe`** (Inno Setup, en español): asistente con casillas para el icono del escritorio, arranque con Windows e instalación de Ollama; **lleva Python incluido** (no descarga nada de Python), no abre ninguna ventana negra, actualiza sin tocar tus datos y se desinstala desde *Aplicaciones* (pregunta si borrar los datos). Se crea con `CREAR_SETUP.bat`.

### Cambiado

* **Nuevo logo y tema morado** en toda la interfaz (claro y oscuro), la página de acceso, el manifiesto de la web y los iconos de Windows.
* **Pedir una receta da la receta.** Antes la IA a veces contestaba «voy a revisar la despensa» y se quedaba ahí. Ahora BRAIN consulta la despensa por su cuenta antes de responder y, si el modelo solo anuncia lo que va a hacer, se le obliga a hacerlo. Vale para cualquier otra petición.
* El nombre «Luis» ya no está escrito en la personalidad de BRAIN.

### Verificado

393 tests (antes 353) y una prueba de punta a punta en un navegador real: todos los paneles nuevos, los diálogos, la búsqueda, rutinas, hábitos, hogar y menú, sin errores de JavaScript.

El instalador `.exe` se escribió según la documentación de Inno Setup, pero no se pudo compilar ni ejecutar en un Windows real al preparar esta versión.

---

## [1.0.5] - 2026-10-15

### Añadido

* **Elegir qué dispositivos de domótica quieres ver.** Botón «Elegir dispositivos» en el panel (y en *Ajustes*): lista por habitación con casillas, buscador y «Todos / Ninguno». Los desmarcados desaparecen del panel y la IA no los controla ni los menciona; los dispositivos nuevos que añadas a Home Assistant aparecen solos.
* **Asistente de primer uso** (Home Assistant y energía), en la propia web: busca Home Assistant en la red, prueba el token y explica cómo conseguirlo; propone los sensores de energía que mejor encajan (producción, consumo, red, batería) y averigua el signo del contador preguntando si ahora compras o vendes; y deja elegir los dispositivos. Aparece solo la primera vez, se puede saltar y se reabre desde *Ajustes*. La llave de Home Assistant nunca se devuelve a la web y solo se configura desde el propio PC.
* **Gastos del hogar**: apunta gastos hablando («he gastado 23 € en el súper»), con categoría deducida del concepto, resumen mensual por categoría y panel «Gastos del mes». Herramientas `anadir_gasto`, `ver_gastos`, `borrar_gasto`.
* **Hábitos diarios con racha**: «bebe 8 vasos de agua», «me he tomado la pastilla». Objetivo por día, progreso y días seguidos (la racha de ayer no se rompe hasta que acabe hoy). Herramientas `crear_habito`, `anotar_habito`, `ver_habitos`, `borrar_habito`.

### Cambiado

* **Avisos vistos al abrirlos**: si el panel de avisos se queda abierto más de 2 segundos, lo que se ve cuenta como visto (si se cierra antes, no; si la pestaña no está visible, tampoco).

### Verificado

Probado de punta a punta en un navegador real (Chromium) contra un Home Assistant simulado: asistente completo (token malo y bueno), ocultar y volver a mostrar un dispositivo, que el asistente no reaparezca, y la regla de los 2 segundos. Tests: 318 -> 353.

---

## [1.0.4] - 2026-10-14

### Corregido

* **Cerrar la ventana no cerraba BRAIN.** BRAIN seguía vivo con el icono junto al reloj. Ahora, al cerrar la ventana, BRAIN se cierra del todo (programa, icono y ventana). Quien prefiera el comportamiento anterior (seguir en segundo plano para que suenen los avisos) puede activarlo en *Ajustes* o en el menú del icono: "Seguir en segundo plano al cerrar la ventana".
* **El icono junto al reloj se quedaba "fantasma".** Al salir se mataba el proceso del icono a la fuerza y Windows no lo retiraba hasta pasar el ratón por encima. Ahora BRAIN le pide que se oculte y se libere él mismo (y si BRAIN desaparece de golpe, el icono se quita solo en 1 s en vez de 3).
* **"Salir de BRAIN" dejaba la ventana abierta**, mostrando una página muerta. Ahora se cierra la ventana (y todos los procesos de Edge/Chrome que hubiera lanzado).
* **Pantalla negra de consola.** `INICIAR.bat` mantenía una ventana de consola abierta todo el rato. Ahora `main.py --escritorio` se relanza solo con `pythonw.exe` (sin consola) y esa ventana se cierra enseguida. Además, todos los programas auxiliares que BRAIN lanza (nvidia-smi, tailscale, netstat, ollama, pip) se ejecutan sin ventana: sin consola, Windows abría una ventana negra por cada uno.
* Sin consola no había dónde leer los errores de arranque: ahora se anotan en `datos/logs/errores.log` y se muestra un cuadro de Windows.
* El icono junto al reloj se lanza con el script codificado (`-EncodedCommand`), sin depender de comillas ni acentos.
* Pulsar el icono con la ventana ya abierta (o minimizada) ahora la trae al frente.
* `CERRAR_BRAIN.bat` ahora pide a BRAIN que salga él mismo (`main.py --cerrar`) y solo lo mata si no responde; ya no mata cualquier `python main.py` del equipo.

* **Instalador: fallo al instalar Python (código 1603).** Causa hallada en el registro de winget: fallaba el paquete de *tests* de Python (`test_JustForMe`), no necesario para BRAIN. Ahora se instala Python reducido (`Include_test=0 Include_doc=0 Include_tcltk=0 Include_dev=0`) antes de probar winget. Ahora busca Python también en el registro de Windows y en cualquier carpeta `Python3*` (aunque no esté en el PATH), instala con winget solo para el usuario, guarda el registro de la instalación y, si falla, explica qué hacer (reiniciar, desinstalar Python anterior, instalarlo a mano). Y si Windows Installer falla (1603), el instalador usa una **copia portable de Python** (zip de python.org, carpeta `python` dentro de BRAIN) que no necesita instalador; BRAIN solo usa la biblioteca estándar. Todos los `.bat` (domótica, energía, acceso, diagnóstico, mejorar IA, iniciar, cerrar) buscan primero esa copia portable; antes decían «no encuentro Python». Limitación: sin `pip`, así que la instalación opcional de la voz (Whisper) no funcionará con esa copia.

### Añadido

* El menú del icono muestra casillas marcadas (avisos silenciados, segundo plano, arrancar con Windows) y *Ajustes* tiene los interruptores correspondientes.
* `main.py --cerrar`.
* Cerrar la sesión de Windows o Ctrl+C también cierran icono y ventana.

### Sin verificar en Windows real

Los cambios de icono, ventana y `pythonw` se programaron según el comportamiento documentado de Windows y se cubrieron con tests simulados (318 pasan), pero no se pudieron ejecutar en un Windows real.

---

## [1.0.3] - 2026-10-12

### Corregido

* `CONFIGURAR_ACCESO.bat` daba "BRAIN respondio con el codigo 403" sin explicar nada. Ahora la autoprueba muestra el código, la versión de BRAIN que contesta, el puerto y la respuesta, y avisa si lo que responde es una **copia antigua** de BRAIN que sigue abierta (que no entiende las direcciones de Tailscale y las rechaza con 403). BRAIN anuncia su versión en la cabecera `Server`, y el 403 indica el `Host` recibido.
* `CERRAR_BRAIN.bat` cierra también las copias antiguas (modo `--web`), no solo las del programa de escritorio.

---

## [1.0.2] - 2026-10-12

### Corregido

* **"Salir de BRAIN" del icono junto al reloj no cerraba BRAIN.** El icono avisaba a BRAIN por una tubería entre procesos y lanzaba un hilo con código de PowerShell que no puede ejecutarse fuera del hilo principal. Ahora el icono pide cada acción a BRAIN por su dirección local (`/api/escritorio/mostrar|silencio|autoarranque|salir`, solo desde el propio PC), BRAIN responde antes de cerrarse y el icono desaparece solo si BRAIN deja de existir. Verificado que el proceso termina y limpia su archivo de instancia.
* El icono usa fotogramas BMP (el formato más compatible con `System.Drawing.Icon`) en lugar de PNG.

### Añadido

* **Cerrar BRAIN del todo** de dos formas más, por si el icono no aparece: botón en *Ajustes* de la propia ventana y `CERRAR_BRAIN.bat`.

---

## [1.0.1] - 2026-10-12

### Corregido

* **Acceso desde el móvil: "Esta página no funciona".** (a) Un fallo inesperado dentro del servidor cortaba la conexión sin respuesta (el navegador lo muestra como "no ha enviado ningún dato"); ahora responde con un error 500 legible y lo anota en el registro. (b) La pantalla de contraseña se enviaba con código 401, que algunos navegadores sustituyen por su error genérico; ahora se envía con 200. (c) `tailscale serve` se publica ahora apuntando explícitamente a `http://127.0.0.1:<puerto>`, y si BRAIN tuvo que usar otro puerto distinto del 8765 se republica solo. (d) `CONFIGURAR_ACCESO.bat` ya no da el trabajo por bueno sin más: comprueba que BRAIN responde con el nombre privado de Tailscale y muestra lo que Tailscale tiene publicado.

---

## [1.0.0] - 2026-10-12

### Añadido

* **BRAIN como programa de escritorio** (`python main.py --escritorio`, o el icono BRAIN): ventana propia sin pestañas (Microsoft Edge o Chrome en modo aplicación, con perfil aparte e independiente de Brave), icono junto al reloj con menú (*Abrir*, *Silenciar avisos*, *Arrancar con Windows*, *Salir*), copia única (abrirlo dos veces solo enseña la ventana) y arranque con Windows en segundo plano (`--segundo-plano`), para que los avisos y recordatorios suenen aunque la ventana esté cerrada. Sin icono de bandeja, cerrar la ventana cierra BRAIN.
* **Logo e iconos** originales de BRAIN (dos hemisferios con red neuronal y una chispa ámbar): `brain.ico` para Windows, PNG 192/512 y de Apple para el móvil.
* **Instalador `Setup.exe`**: `CREAR_SETUP.bat` lo construye con IExpress (incluido en Windows). Instala en `%LOCALAPPDATA%\BRAIN`, conserva los datos al actualizar, prepara Python, Ollama y el modelo, crea los accesos directos con el logo y se desinstala desde *Aplicaciones* (pregunta si borrar también los datos). `INSTALAR.bat` también crea ahora los iconos del escritorio y del menú Inicio y activa el arranque con Windows.
* **Sonidos propios desde la interfaz**: engranaje de **Ajustes** → subir un `.wav`, `.mp3` u `.ogg` (máx. 3 MB; nombre saneado, solo esas extensiones), elegir sonido por tipo de aviso con prueba al instante y quitar sonidos subidos.
* **Acceso desde el móvil y otros PC** (Tailscale): `CONFIGURAR_ACCESO.bat` / `--configurar-acceso` pone la contraseña, detecta el nombre privado `*.ts.net` y publica BRAIN con `tailscale serve` (HTTPS, sin abrir puertos del router). Capa de seguridad nueva (`brain/web/acceso.py`): contraseña con PBKDF2-SHA256 (200.000 vueltas), sesión en cookie firmada con HMAC (`HttpOnly`, `SameSite=Strict`, `Secure` con HTTPS, 30 días, se invalida al cambiar la contraseña), bloqueo de 60 s tras 5 fallos, comprobación de `Host` y `Origin`, y sin contraseña configurada el acceso externo queda cerrado. Desde el propio PC no se pide contraseña; cambiar la contraseña o enseñar la ventana solo se puede desde el PC.
* **App instalable en el móvil** (PWA): manifiesto, iconos y *service worker*; pantalla de entrada propia.
* README en inglés rediseñado (capturas reales claro/oscuro/móvil, tabla de requisitos), `README.es.md` con el anterior, `LICENSE` (MIT) y `REMOTE_ACCESS.md`.

### Corregido

* **Micrófono: remuestreo con filtro paso bajo.** Al bajar el audio de 44,1/48 kHz a 16 kHz se usaba interpolación lineal (servidor) o medias de tramos (navegador), que no filtran: las frecuencias altas se plegaban sobre la voz (un tono de 15 kHz reaparecía con el 72 % de su fuerza). Ahora ambos usan un filtro sinc con ventana de Blackman antes de decimar (el mismo tono queda en 0,0000 y la voz en 1,000). Gracias al comentario recibido.

### Cambiado

* `INICIAR.bat` abre el programa de escritorio; el modo navegador pasa a `INICIAR_NAVEGADOR.bat`.
* El icono de la web pasa del favicon dibujado a mano al logo nuevo.
* Tests: 253 -> 297.

### Sin verificar en Windows real

La bandeja (PowerShell `NotifyIcon`), la ventana de Edge en modo aplicación, el `Setup.exe` (IExpress), el registro de autoarranque y Whisper con audio real se escribieron según el comportamiento documentado pero no se pudieron ejecutar en un Windows real al preparar esta versión.

---

## [0.10.0] - 2026-10-11

### Añadido

* **Resumen diario proactivo**: cada mañana (por defecto a las 8:30, si BRAIN está abierto; si lo abres más tarde llega entonces, hasta las 21:00) te llega un aviso con tu agenda de hoy y mañana, tareas, recordatorios, lista de la compra, producción solar de ayer, alertas de sensores, garantías que caducan y tu peso. Herramientas `ver_resumen_diario` y `configurar_resumen_diario` ("mándame el resumen a las 7:45").
* **Avisos con sonido**: centro de avisos (campana en la web, histórico en SQLite) con notificaciones de Windows y sonido propio. Cada tipo de aviso (`alerta`, `recordatorio`, `resumen`, `automatizacion`, `energia`, `info`) puede tener su sonido: copia archivos `.wav`, `.mp3` u `.ogg` en `datos/sonidos/` y pídele a BRAIN "pon el sonido campana.wav a los recordatorios". Franja de "no molestar" (por defecto 23:00-07:00; las alertas críticas suenan siempre) y modo silencio. Recordatorios ("recuérdame en 20 minutos sacar el pollo") y aviso 30 minutos antes de los eventos de la agenda con hora. Herramientas: `crear_recordatorio`, `ver_recordatorios`, `cancelar_recordatorio`, `ver_avisos`, `marcar_avisos_leidos`, `ver_sonidos`, `asignar_sonido`, `configurar_avisos`, `probar_aviso`.
* **Automatizaciones en lenguaje natural**: "cuando las placas pasen de 3 kW avísame", "todas las noches a las 23:30 apaga las luces". Disparadores por hora (con días), por estado de un dispositivo o por energía; acciones de aviso, encender, apagar y escena (nunca cerraduras, garajes ni alarmas). Herramientas `crear_automatizacion`, `ver_automatizaciones`, `borrar_automatizacion`, `activar_automatizacion`, `ejecutar_automatizacion`.
* **Optimizador de energía**: con el histórico del inversor, `ver_consejo_energia` dice a qué horas sobra producción solar (las mejores para lavadora, lavavajillas o termo), cuándo consume más la casa y cómo va la producción diaria.
* **Báscula por imagen**: el botón de la cámara del chat envía una captura de la app de tu báscula; un modelo de visión de Ollama lee el peso (y grasa, IMC, agua, masa muscular, etc. si salen), BRAIN valida los números y lo guarda. Los datos fuera de rango se rechazan en vez de guardarse mal. Necesita un modelo con visión instalado (BRAIN te lo dice si no lo hay). Herramienta `ver_medidas_corporales`.
* **Electrodomésticos**: guarda marca, modelo, fecha de compra y garantía de cada aparato; si falla uno, `consultar_electrodomestico` junta su ficha con los fragmentos de sus manuales en `datos/documentos/` para diagnosticar. El resumen diario avisa de las garantías que caducan. Herramientas `anadir_electrodomestico`, `ver_electrodomesticos`, `quitar_electrodomestico`, `consultar_electrodomestico`.
* **Conversaciones en paralelo**: pestañas en el chat para tener varias conversaciones independientes (por ejemplo una solo de recetas), cada una con su historial y, si quieres, un tema que BRAIN sigue solo en ella.

### Cambiado

* **La IA recibe solo las herramientas del tema**: con 70 herramientas, sus descripciones ocupaban unos 11.000 tokens de los 16.384 de contexto y habrían vuelto las respuestas vacías. Ahora en cada pregunta se envían solo las de los temas de los que se habla (y de lo último de la conversación); el resto siguen disponibles cuando toca.
* Herramientas totales: 48 -> 70.

---

## [0.9.0] - 2026-10-11

### Añadido

* **Base de datos SQLite** (`brain/core/database.py`, archivo `datos/brain.db`, solo biblioteca estándar): peso, lecturas de sensores, producción solar diaria y un histórico nuevo de energía en tiempo real pasan de JSON a tablas con índices por fecha. Cada operación usa `with sqlite3.connect(...)` (se confirma entera o se deshace) y los datos antiguos se migran solos al primer arranque (queda un `.premigracion` de cada JSON). Las 42 herramientas anteriores conservan su firma. Despensa, compra, agenda, memoria y configuración siguen en JSON.
* **Planificador en segundo plano** (`brain/core/scheduler.py`): un hilo propio que arranca con `main.py` sin bloquear la web ni la consola; un error en una tarea se anota y nunca la detiene. Tareas por defecto: copia de seguridad diaria y sondeo de Home Assistant cada 120 s (`BRAIN_SONDEO_SEGUNDOS`), que guarda la energía en el histórico y vigila sensores de humo, gas, CO, fugas de agua y similares. `BRAIN_PLANIFICADOR=0` lo desactiva.
* **Copias de seguridad** (`brain/modules/sistema.py`): `crear_copia_seguridad`, `ver_copias_seguridad` y `restaurar_copia_seguridad`. ZIP `backup_AAAAMMDD_HHMMSS.zip` en `datos/backups/` con manifiesto de sumas SHA-256 (no incluye los modelos de voz, que se pueden volver a bajar). Solo se conservan las 5 últimas. Restaurar valida el ZIP, guarda antes el estado actual (`prerestauracion_*.zip`) y lo recupera si algo falla. Panel "Copias de seguridad" en la web.
* **`anadir_faltantes_receta_a_compra`**: compara los ingredientes de una receta con frigorífico, congelador, despensa y básicos de casa y apunta de una sola vez en la compra los que faltan o están agotados, sin duplicar lo que ya estaba en la lista. Entiende "2 huevos", "200 g de harina" y plurales.
* **Documentos locales** (`brain/modules/documentos.py`): `buscar_en_documentos` y `leer_documento` sobre los `.txt`, `.md` y `.json` de `datos/documentos/`, con fragmentos y puntuación BM25 en Python puro (sin embeddings). El índice se actualiza solo al cambiar los archivos.

### Cambiado

* Herramientas totales: 42 -> 48 (6 nuevas: `anadir_faltantes_receta_a_compra`, `crear_copia_seguridad`, `ver_copias_seguridad`, `restaurar_copia_seguridad`, `buscar_en_documentos`, `leer_documento`).

---

## [0.8.0] - 2026-10-09

### Corregido

* **Respuestas vacías ("No he podido generar una respuesta")**: las descripciones de las herramientas ocupan unos 5.000 tokens y la memoria de trabajo de la IA era de 8.192, así que el modelo perdía sus instrucciones. Ahora son 16.384, los mensajes largos se guardan recortados en el historial y, si el modelo contesta vacío, se le pide una vez más antes de rendirse (con un mensaje útil si falla).
* **Una lista pegada acababa en la lista de la compra**: ahora una lista larga de productos (como las de un pedido del supermercado) se guarda directamente en la despensa, sin pasar por la IA, y solo va a la compra si lo dices ("...a la lista de la compra").
* El analizador de listas entiende `Nombre: 2 unidades`, `unids`, `uds`, `aprox.`, `Huevos (12)`, títulos que acaban en ":" y una frase de introducción antes de la lista.
* Móvil: el chat ya no se sale de la pantalla.

### Añadido

* **Importar lista** (botón en la despensa y en la compra): pegas el texto tal cual, eliges el sitio (despensa, nevera, congelador o compra), BRAIN te enseña lo que ha entendido y lo añade al confirmar.
* **Borrar**: botón × en cada producto, "Vaciar" (con confirmación) y herramientas `quitar_de_compra`, `vaciar_lista_compra`, `borrar_del_inventario`, `vaciar_inventario` ("borra la lista de la compra" ya funciona).
* **Recetas con tu despensa**: `ingredientes_disponibles` da a la IA lo que hay en casa más los **básicos** (agua, aceite, sal, azúcar, harina, especias...). Los básicos se pueden editar ("ya no tengo comino", `anadir_basico`, `quitar_basico`, `ver_basicos`) y se ven en el panel.
* **Domótica en el panel**: los dispositivos encontrados aparecen por habitación, con un interruptor para encender o apagar (luces, enchufes, ventiladores, persianas, climatización, televisiones) y botones para las escenas. Sigue sin poder tocar cerraduras, puertas, garajes ni alarmas.
* **Micrófono que funciona en Brave** (y en cualquier navegador): la web graba, BRAIN transcribe en tu PC con Whisper (`faster-whisper`) y el audio no sale del ordenador. Se instala una vez con el botón "Instalar voz" (unos 500 MB). En Chrome y Edge se sigue usando el reconocimiento del propio navegador si no lo instalas.
* **Interfaz nueva**: tema claro y oscuro (con botón), energía en tiempo real arriba a la derecha, chat con negritas y listas, versión móvil con pestañas.

### Quitado

* La tarjeta "Producción solar (histórico)": en su lugar está "Energía ahora".

---

## [0.7.0] - 2026-10-07

### Corregido

* **Los productos no se guardaban en el inventario** (y la IA decía que sí): cualquier herramienta con un parámetro llamado `nombre` (`anadir_inventario`, `quitar_inventario`) fallaba siempre con "got multiple values for argument 'nombre'". Arreglado de raíz y con test de regresión.
* Cantidades con texto ("1 unidad", "2 uds", "1,5 kg", "dos") ya no dan error.
* Los argumentos inventados por la IA se ignoran en vez de fallar; una ubicación desconocida ("armario de la cocina") va a la despensa; la memoria acepta cualquier tipo desconocido y "todo/recuerdos" para verlo todo.
* La IA puede encadenar hasta 12 pasos (antes 6) y, si no llega a terminar, lo dice con claridad en vez de inventar que lo hizo.
* **Diagnóstico**: ya no se rompe en Windows por la codificación de `netstat`/`tasklist`.
* **Instalador**: ya no da un falso "Ollama sigue sin tener ningún modelo" tras descargarlo bien; BRAIN comprueba por sí mismo que el modelo aparece en Ollama y, si no, lo dice con instrucciones.

### Añadido

* **Carga masiva**: `anadir_varios_inventario` y `anadir_varias_a_compra` entienden listas pegadas tal cual ("Leche entera, 2 unidades", "2 x huevos", "Pan x3"), en una sola operación.
* **"Se ha acabado"**: `se_ha_acabado` quita el producto del inventario y lo apunta en la lista de la compra. Gastar la última unidad con `quitar_inventario` también lo apunta.
* **Panel de la despensa** en la interfaz web: todo el inventario agrupado por ubicación, con cantidades.
* **Energía en tiempo real**: panel "Energía ahora" (producción, consumo, compra/venta a la red, batería) que se actualiza cada 5 segundos, y herramienta `ver_energia_ahora` ("¿cuánto estoy consumiendo?"). Lee el inversor y el contador a través de Home Assistant (Huawei, Fronius, SolarEdge, Growatt, Solax, GoodWe, Victron, Shelly...). Detecta los sensores solo; `CONFIGURAR_ENERGIA.bat` permite elegirlos a mano.

---

## [0.6.0] - 2026-10-07

### Añadido

* **Domótica con Home Assistant**: BRAIN controla luces (encender, apagar, brillo, color, tono blanco), enchufes, persianas, termostatos y escenas, y lee sensores. Funciona con cualquier marca que tenga Home Assistant. Entiende nombres y habitaciones ("la luz del salón", "todas las luces de la cocina") y pregunta si hay dudas.
  * 8 herramientas nuevas: `encender`, `apagar`, `regular_luz`, `mover_persiana`, `poner_temperatura`, `activar_escena`, `ver_dispositivos`, `estado_dispositivo`.
  * `CONFIGURAR_DOMOTICA.bat`: asistente que busca Home Assistant y prueba la conexión.
  * Seguridad: nunca abre cerraduras, puertas, garajes ni portones, ni toca alarmas (solo lectura).
  * Guía: `SMART_HOME_GUIDE.md`.
* **Elección automática del mejor modelo de IA según el PC** (`MEJORAR_IA.bat` / `main.py --mejorar-ia`): mide RAM, tarjeta NVIDIA (VRAM) y disco libre y elige entre Qwen 3.8 27B, Gemma 4 (26B, 12B, E4B, E2B) o Qwen 3 4B. Si una descarga falla, prueba el siguiente más pequeño. El instalador usa este mismo sistema.
* El diagnóstico muestra las características del equipo, el modelo ideal, lo que ve `ollama list` y qué programa escucha en el puerto de Ollama.

### Corregido

* **«IA no disponible» tras instalar**: BRAIN solo intentaba arrancar Ollama una vez (8 s). Ahora lo reintenta solo en segundo plano (hasta 90 s por intento), la página consulta más a menudo mientras tanto y hay un botón **Reintentar**.
* **«Ollama funciona pero no tiene ningún modelo»**: BRAIN descarga ahora el modelo a través del mismo Ollama que luego usa (antes, `ollama pull` podía instalarlo en otro sitio). La interfaz web ofrece un botón **Descargar IA** con barra de progreso.
* BRAIN respeta la variable `OLLAMA_HOST`, igual que el comando `ollama`.
* El instalador comprueba al final que el modelo aparece de verdad en Ollama.

---

## [0.5.0] - 2026-10-07

### Añadido

* **Soporte completo para Windows 10 y 11**:
  * `INSTALAR.bat`: instala Python y Ollama si faltan, descarga un modelo de IA, comprueba BRAIN y crea un acceso directo en el escritorio.
  * `INICIAR.bat` (interfaz web), `INICIAR_CONSOLA.bat` (chat en la ventana negra) y `DIAGNOSTICO.bat`.
  * Consola en UTF-8: se acabaron los errores con tildes, eñes y emojis en la consola de Windows.
  * Escritura de datos tolerante a los bloqueos de antivirus / OneDrive.
* **Interfaz web local** (`http://127.0.0.1:8765`): chat, panel con peso, agenda, compra, energía solar, dictado por voz y lectura en voz alta. Solo accesible desde el propio equipo.
* **Chat por consola** (`python main.py --consola`) con comandos `/ayuda`, `/herramientas`, `/modelos`, `/limpiar`, `/salir`.
* `python main.py --diagnostico` para ver qué está instalado y qué falla.
* **Memoria persistente de la conversación**: BRAIN recuerda lo hablado aunque se cierre y se vuelva a abrir.
* **Memoria permanente**: herramientas `recordar`, `consultar_memoria` y `olvidar`; lo recordado se incluye siempre en el contexto de la IA.
* **Consultas históricas**: `peso_en_fecha`, `historial_peso` (con variación entre registros).
* **Varias herramientas en una misma respuesta** (hasta 6 pasos encadenados).
* **22 herramientas** nuevas para Inventario, Compras, Calendario/Agenda, Energía solar, Memoria y Sensores.
* "Tool calling" nativo de Ollama, con respaldo automático a órdenes JSON en texto para modelos que no lo soportan.
* La IA recibe la personalidad (`personalidad.md`), la fecha y hora actuales y la memoria permanente.
* Tests offline con un Ollama simulado (72 pruebas, no necesitan IA real ni tocan tus datos) y `scripts/probar_ia.py` para probar con tu Ollama real.
* Registro de errores y eventos en `datos/logs/`.
* `.gitattributes` (los `.bat` mantienen saltos de línea de Windows) y `pyproject.toml` (Black).

### Modificado

* Todos los datos viven ahora en `datos/` (se fusionó la carpeta duplicada `brain/datos/`).
* `guardar_peso` y la producción solar actualizan el registro del día en vez de duplicarlo; la fecha es opcional (por defecto, hoy).
* Los módulos comparten una clase base (`ModuloBase`) en lugar de repetir código.
* `brain.core` carga `Brain` de forma diferida para evitar importaciones circulares.
* `requirements.txt` ya no lista paquetes (BRAIN solo usa la biblioteca estándar); las herramientas de desarrollo pasan a `requirements-dev.txt`.
* Ollama: se usa `127.0.0.1` en lugar de `localhost` (en Windows `localhost` suele resolverse a IPv6), se ignora el proxy del sistema y se amplía el contexto a 8192 tokens.

### Corregido

* La conversación no recordaba mensajes anteriores (el historial no llegaba a la IA).
* Errores de codificación al imprimir con la consola de Windows.
* Tests que escribían en los datos reales y dependían de que Ollama estuviera encendido.
* Datos duplicados de pruebas en peso, producción solar e inventario.

---

## [0.4.0] - 2026-08-10

### Añadido

* Sistema de inteligencia artificial local mediante Ollama.
* Cliente Python para comunicación con la API de Ollama.
* Capa `BrainAI` para abstraer el proveedor de inteligencia artificial.
* Detección de modelos disponibles.
* Soporte para Qwen 3 4B y Qwen 3 8B.
* Sistema de herramientas registrables mediante decoradores.
* Registro central de herramientas.
* Ejecutor de herramientas.
* Primeras herramientas funcionales para el módulo Salud:

  * `guardar_peso`
  * `obtener_peso`
* Integración entre IA y herramientas.
* Capa básica de conversación.
* Historial de conversación.
* Tests para herramientas, IA y conversación.
* `.gitignore` para excluir cachés, entornos virtuales y archivos temporales.

### Modificado

* Reestructurado el núcleo de BRAIN.
* Centralizado el acceso a datos mediante `DataManager`.
* Mejorado el cargador dinámico de módulos.
* Migrados los módulos a la nueva arquitectura.
* Actualizado `main.py` para utilizar la nueva arquitectura.
* Separada la capa de IA de la lógica principal de BRAIN.
* Separado el sistema de herramientas de los módulos.
* Almacenamiento organizado por módulos mediante archivos JSON.

### Eliminado

* `brain/herramientas.py`, sustituido por el nuevo sistema de herramientas.
* Archivos `.pyc` y directorios `__pycache__` que estaban bajo control de Git.

### Estado

BRAIN dispone por primera vez de un flujo funcional completo:

```text
Usuario
   ↓
BRAIN
   ↓
IA local
   ↓
Decisión
   ↓
Herramienta
   ↓
Módulo
   ↓
DataManager
   ↓
Datos JSON
```

La siguiente etapa se centrará en memoria persistente, consultas históricas y una integración más profunda entre conversación, memoria y herramientas.

---

## [0.3.0] - 2026-08

### Añadido

* Núcleo modular de BRAIN.
* Sistema de módulos.
* `DataManager`.
* Gestor de conocimiento.
* Persistencia independiente por módulo.
* Migración del módulo Inventario a `inventario.json`.
* Estructura modular para Salud, Energía, Inventario y otros módulos.

---

## [0.2.0]

### Añadido

* Arquitectura inicial de BRAIN.
* Sistema inicial de conocimiento.
* Persistencia de datos.
* Primer programa funcional.
* Entorno virtual de Python.
* Formateo mediante Black.
