# Connect Smart Life / Tuya to BRAIN

BRAIN can connect to devices in a Smart Life account through Tuya Cloud. Device
commands and status requests go through Tuya's cloud service, so this first
integration requires an internet connection. BRAIN does not need the Smart Life
password; the Tuya project credentials are stored in BRAIN's local data folder.

## Set up the Tuya cloud project

1. Sign in to the [Tuya IoT Development Platform](https://iot.tuya.com/) and
   create a Cloud Development project for a smart home.
2. Select the data center that matches the region selected in BRAIN. For Spain,
   select the Europe data center.
3. Add the Smart Home / IoT Core APIs required for device status and control.
4. Link your Smart Life app account to the project from the project's Devices
   or Link App Account page. Scan the QR code with Smart Life while signed in to
   the account that owns the lights.
5. Copy the project's **Access ID** and **Access Secret**. Do not share them or
   paste them into a chat with the AI.
6. In BRAIN, open **Settings → Tuya / Smart Life**, select the project region,
   enter the two project credentials and press **Test and connect**.

If BRAIN reports no linked devices, check that the Smart Life QR link is still
active, the correct data center was selected, and the project has the required
API permissions. Tuya's cloud project setup is described in its
[Cloud Development documentation](https://developer.tuya.com/en/docs/im-project-services/Cloud-self-development?id=Kb3o4z4ll4v9d).

## Current support

BRAIN imports Tuya light devices with a reported on/off switch. It supports
turning those lights on and off and brightness when the device reports a
recognized brightness datapoint. Color and scene control, other Tuya device
types, live push updates and camera feeds are not part of this first pass.

