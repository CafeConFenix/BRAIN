# Conectar Smart Life / Tuya con BRAIN

BRAIN accede a tus dispositivos Smart Life a través de Tuya Cloud. Para esta
primera integración se necesita conexión a internet. No introduzcas aquí tu
contraseña de Smart Life: BRAIN usa las credenciales del proyecto Tuya y las
guarda en la carpeta local de datos.

## Preparar el proyecto Tuya

1. Inicia sesión en la [plataforma de desarrolladores de Tuya](https://iot.tuya.com/)
   y crea un proyecto **Cloud Development** para un hogar inteligente.
2. Elige el centro de datos que coincida con BRAIN. En España, selecciona
   **Europa**.
3. Habilita los servicios de API necesarios para consultar y controlar
   dispositivos.
4. Vincula al proyecto la cuenta de Smart Life que tiene tus luces. Escanea el
   QR del proyecto desde Smart Life, con esa cuenta iniciada.
5. Copia el **Access ID** y **Access Secret** del proyecto.
6. En BRAIN, abre **Ajustes → Tuya / Smart Life**, elige Europa, pega las dos
   claves y pulsa **Probar y conectar Smart Life**.

Si no aparecen dispositivos, comprueba el centro de datos, los permisos de API
y que la vinculación por QR de Smart Life siga activa. [Guía oficial de Tuya](https://developer.tuya.com/en/docs/im-project-services/Cloud-self-development?id=Kb3o4z4ll4v9d).

## Funciones incluidas en esta primera versión

BRAIN importa las luces Tuya que comuniquen un estado de encendido y apagado.
Puede encenderlas y apagarlas, y ajustar brillo si el dispositivo publica un
datapoint compatible. Los comandos pasan por la nube de Tuya. Color, escenas,
actualizaciones instantáneas y otros tipos de dispositivos todavía no están
incluidos.

