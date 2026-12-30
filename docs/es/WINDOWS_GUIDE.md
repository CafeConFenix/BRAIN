# BRAIN en Windows: guía paso a paso

No hace falta saber programar. Necesitas Windows 10 u 11, conexión a internet (solo para instalar) y unos 6 GB libres en el disco.

## 1. Instalar (solo una vez)

1. Descomprime la carpeta de BRAIN donde quieras (por ejemplo `C:\BRAIN`). **No la uses desde dentro del ZIP**: primero hay que extraerla.
2. Abre PowerShell en la carpeta de BRAIN y ejecuta `powershell -ExecutionPolicy Bypass -File .\scripts\instalar.ps1`.
   * Si Windows muestra *"Windows protegió su PC"*: pulsa **Más información** y después **Ejecutar de todas formas**. Es normal con archivos descargados.
   * Si pide permiso para instalar programas, acepta.
3. Espera. La primera vez tarda **entre 5 y 20 minutos** porque descarga Python, Ollama y el modelo de IA (unos 2,5 GB). No cierres la ventana.
4. Al terminar verás un mensaje verde y se habrá creado un icono **BRAIN** en el escritorio.

El instalador mide tu PC (memoria, tarjeta gráfica NVIDIA y espacio en disco) y descarga el mejor modelo de IA que le cabe, de 2,5 a 18 GB según el equipo. Si algún día cambias de PC o de tarjeta gráfica, ejecuta `python main.py --upgrade-model` desde la carpeta de BRAIN y BRAIN elegirá de nuevo.

## 2. Usar BRAIN

Haz doble clic en el icono **BRAIN** del escritorio (o del menú Inicio).

* BRAIN se abre en una **pestaña nueva de tu navegador habitual**. Ya no aparece en una ventana independiente sin pestañas.
* Junto al reloj de Windows aparece el **icono de BRAIN** (si no lo ves, pulsa la flechita ^ de la barra de tareas). Cerrar la pestaña no detiene BRAIN: sigue en la bandeja y los avisos continúan sonando. Pulsa el icono → *Abrir BRAIN* para abrir otra pestaña.
* Clic derecho en el icono: *Abrir BRAIN*, *Silenciar / activar avisos*, *Arrancar con Windows (sí / no)* y *Salir de BRAIN*.
* Para cerrar BRAIN del todo, usa el menú del icono → *Salir de BRAIN*, Ajustes → *Cerrar BRAIN del todo*, o ejecuta `python main.py --close` desde PowerShell.
* Si BRAIN ya está abierto, al iniciarlo otra vez se reutiliza el mismo servidor y se abre otra pestaña, sin arrancar una segunda copia.

### Sonidos de los avisos

Pulsa el engranaje de arriba a la derecha → **Sonidos de los avisos** → *Añadir un sonido* y elige un archivo `.wav`, `.mp3` u `.ogg` (máximo 3 MB). Después elige qué sonido suena para cada tipo de aviso (alertas, recordatorios, resumen del día…). Al elegirlo lo oirás una vez de prueba.

La primera respuesta tarda más (el modelo se carga en memoria). Las siguientes son más rápidas. Sin tarjeta gráfica, cada respuesta puede tardar de 10 a 60 segundos: es normal.

### Qué puedes decirle

Escribe como hablarías con una persona:

* «Hoy peso 88,4»
* «¿Cuánto pesaba el 5 de agosto?» · «¿Cómo ha evolucionado mi peso?»
* «Apunta leche y pan en la lista de la compra» · «¿Qué hay en la compra?» · «Ya he comprado la leche»
* «Tengo dentista el viernes a las 18:30» · «Apúntame que tengo que pagar la luz» · «¿Qué tengo esta semana?»
* «Las placas han producido 32,5 kWh hoy» · «¿Cuánto han producido esta semana?» · «¿Cuánto estoy consumiendo ahora?»
* «He metido 6 huevos en la nevera» · «¿Cuántos huevos quedan?» · «Se ha acabado el aceite» (lo apunta en la compra solo)
* Pega una lista entera de productos («Leche: 6 unidades», «Arroz, 2», «2 x huevos»...) y BRAIN la guarda **en la despensa** de una vez. También puedes usar el botón **Importar lista** del panel, que te enseña lo que ha entendido antes de guardar. Para la compra, empieza el mensaje con «lista de la compra».
* «¿Qué puedo cocinar hoy?» · «Dame una receta con lo que tengo» (usa la despensa y los básicos de casa: aceite, sal, agua, harina, azúcar y especias)
* «Borra la lista de la compra» · «Quita el pan de la compra» · «Ya no tengo comino» (lo quita de los básicos)
* «Enciende la luz del salón» · «Baja la persiana del dormitorio» · «Pon el termostato a 22» (necesita [`SMART_HOME_GUIDE.md`](SMART_HOME_GUIDE.md))
* «Recuerda que mi hermana se llama Ana» · «¿Qué sabes de mí?» · «Olvida lo de mi hermana»

### El micrófono

Pulsa 🎤 y habla; BRAIN envía lo que dices cuando haces una pausa.

* **Chrome y Edge**: funciona sin instalar nada.
* **Brave** (y otros navegadores): la primera vez te ofrece **Instalar voz** (una sola vez, unos 500 MB). Después reconoce tu voz en tu propio PC, sin enviar nada a internet. Tarda unos segundos en transcribir.
* Si el navegador pregunta por el permiso del micrófono, acéptalo. Si lo bloqueaste antes, pulsa el candado de la barra de direcciones y permítelo.

La casilla «Leer las respuestas en voz alta» hace que BRAIN hable.

Si prefieres la ventana negra sin navegador, usa **`python main.py --console`**.

## 3. Dónde se guardan tus datos

En la carpeta `datos` dentro de BRAIN, como archivos de texto. Para hacer una **copia de seguridad**, copia esa carpeta. Para pasar BRAIN a otro PC, copia toda la carpeta de BRAIN.

## 4. Si algo falla

Ejecuta **`python main.py --diagnose`** desde PowerShell: te dice qué está instalado y qué no.

| Síntoma | Solución |
| --- | --- |
| «No encuentro Python» | Ejecuta `powershell -ExecutionPolicy Bypass -File .\scripts\instalar.ps1`. Si lo acabas de instalar, cierra todo y vuelve a intentarlo. |
| «No encuentro Ollama» / «Ollama apagado» | Ejecuta `powershell -ExecutionPolicy Bypass -File .\scripts\instalar.ps1`, o abre **Ollama** desde el menú Inicio y espera unos segundos. |
| «IA no disponible» al abrir | Espera: la primera vez Ollama tarda hasta un minuto en arrancar. BRAIN lo reintenta solo; también puedes pulsar **Reintentar**. |
| «Ollama funciona pero no tiene ningún modelo» | Pulsa el botón **Descargar IA** que aparece en el aviso (o ejecuta `python main.py --upgrade-model`). Si vuelve a pasar, ejecuta `python main.py --diagnose`: dice qué ve `ollama list` y qué programa usa el puerto de Ollama. |
| Las respuestas tardan muchísimo | Tu PC es justo para ese modelo. Abre una consola (`cmd`) y escribe `ollama pull qwen3:4b`; BRAIN usará el que tenga instalado. |
| El navegador muestra «Sin conexión con BRAIN» | La ventana negra se ha cerrado. Vuelve a abrir BRAIN. |
| El antivirus bloquea algo | El instalador PowerShell es un script de texto plano; puedes revisarlo antes de ejecutarlo. Añade la carpeta de BRAIN a las excepciones si hace falta. |
| El puerto 8765 está ocupado | BRAIN prueba solo con los siguientes puertos; mira la dirección que muestra la ventana negra. |

Si nada de esto funciona, copia el texto de la ventana negra (o el de `python main.py --diagnose`) y pide ayuda con él.

## 5. Controlar las luces y la casa

Mira la guía [`SMART_HOME_GUIDE.md`](SMART_HOME_GUIDE.md). Home Assistant es opcional si usas Tuya/Smart Life directamente; vincula la cuenta Tuya desde **Ajustes → Casa y energía**.

## 6. Cambiar de modelo (opcional)

Lo normal es usar `python main.py --upgrade-model`. Si prefieres otro, abre `cmd` y escribe `ollama pull nombre-del-modelo`. BRAIN usa automáticamente el mejor que encuentre instalado. Para forzar uno: `setx BRAIN_MODEL qwen3:8b` y vuelve a abrir BRAIN.

## 7. Instalador `instalbrain (versión).exe` y desinstalar

Si quieres un instalador con asistente (pantallas de «Siguiente»), abre PowerShell en la carpeta de BRAIN y ejecuta **`./instalador/crear_setup.ps1`**. Tarda un par de minutos (necesita internet solo en ese PC) y deja un archivo **`instalbrain (1.0.6).exe`** en la misma carpeta. Cópialo a cualquier PC con Windows y haz doble clic: **lleva Python dentro**, así que no hay que instalar nada más. El asistente te deja elegir si quieres el icono del escritorio, que BRAIN se abra al encender el ordenador y si instala Ollama (la IA). BRAIN se instala en `%LOCALAPPDATA%\BRAIN`. Si lo ejecutas sobre una versión anterior, la actualiza **sin borrar tus datos**.

La primera vez que abras BRAIN te ofrece, con un botón, descargar el modelo de IA que mejor encaja con tu ordenador (es lo único que tarda). Un detalle: con el Python incluido no se puede instalar el reconocimiento de voz (necesita `pip`); si quieres voz, usa `powershell -ExecutionPolicy Bypass -File .\scripts\instalar.ps1`.

Para desinstalar: *Configuración → Aplicaciones → BRAIN → Desinstalar*. Te pregunta si quieres borrar también tus datos (despensa, compra, conversaciones, copias). Python y Ollama no se tocan; quítalos desde Aplicaciones si ya no los quieres. (Si instalaste con `powershell -ExecutionPolicy Bypass -File .\scripts\instalar.ps1`, basta con borrar la carpeta de BRAIN y los iconos.)

## 8. Desde el móvil u otro ordenador

El acceso desde el móvil no está habilitado en esta versión.
