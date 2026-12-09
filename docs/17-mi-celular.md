# 17 · Mi celular (`nandi-celular`)

App para **ver y manejar el celular desde la computadora**, al estilo de la
duplicación de iPhone en Mac. Python 3 + PySide6, en un solo archivo:
`packages/nandi-celular/nandi-celular.py`. Está en el menú como **"Mi celular"**
y en la bienvenida (tarjeta *Mi celular*).

## Qué se puede hacer

| Teléfono | Qué ofrece | Con qué |
|---|---|---|
| Android 11+ | Ver la pantalla y manejarla con mouse y teclado, con sonido, copiar/pegar y arrastrar archivos | `scrcpy` + `adb` (`android-tools`) |
| Android 11+ | Pasar las fotos nuevas a la PC y enviar archivos al celular | `adb pull` / `adb push` |
| Android | Notificaciones en la PC, responder SMS, portapapeles, batería en la barra | KDE Connect, configurado desde Mi celular |
| iPhone / iPad | Ver la pantalla en la PC (AirPlay) | `uxplay` (compilado en `[nandios]`) |
| iPhone / iPad | Fotos y archivos por cable | Dolphin con `afc:/` (`kio-extras` + `libimobiledevice` + `usbmuxd`) |

**Límite de iPhone:** Apple solo permite controlar un iPhone desde una Mac. La
app lo dice tal cual; no se promete lo que no se puede hacer.

## Android: dos formas de conectar (`nandi-celular` 1.5.0)

Antes la pestaña **Android** abría directo la vinculación por depuración, y
KDE Connect solo aparecía **después**, como un botón escondido
("Activar notificaciones") que además pedía tener ya el celular conectado. No
se entendía que eran **dos conexiones distintas**. Ahora la pestaña abre en un
**inicio con las dos formas, una al lado de la otra**:

| | 1 · Ver y manejar el celular | 2 · Notificaciones, mensajes y archivos |
|---|---|---|
| Con qué | Depuración inalámbrica (`adb` + `scrcpy`) | KDE Connect |
| Qué permite | Ver la pantalla y manejarla con mouse y teclado, pasar fotos y archivos; Wi-Fi o cable | Notificaciones en la PC, responder mensajes, mandar archivos y hacer sonar el celular, por Wi-Fi |
| En el celular | Nada que instalar (Android 11+) | Instalar la app gratuita KDE Connect |
| Botón | *Conectar mi celular* (o *Abrir* si ya está conectado) | *Configurar KDE Connect* (o *Abrir* si ya está vinculado) |

Cada tarjeta muestra su **estado** (● Conectado: nombre / No conectado,
● Vinculado: nombre / No vinculado) y abajo dice **cuál conviene**. Se pueden
usar las dos.

### Página de KDE Connect (tres pasos)

1. **Instalá KDE Connect en el celular:** Play Store o F-Droid; un **QR** lleva
   directo a la página de Play Store
   (`play.google.com/store/apps/details?id=org.kde.kdeconnect_tp`). Si el
   celular ya está conectado por depuración aparece el **atajo «Hacerlo por mí»**
   (el de antes: instala, da los permisos y vincula solo).
2. **Abrila y revisá la Wi-Fi:** misma red, y la red tiene que ser de confianza
   en Seguridad de NandiOS (el firewall de las redes públicas bloquea KDE
   Connect; ver [24](24-seguridad.md)).
3. **Vinculalos:** la lista sale de `kdeconnect-cli -l` (se actualiza cada 4 s y
   con *Buscar de nuevo*). Un celular encontrado muestra **Vincular**
   (`--pair`; el celular pide *Aceptar*). Uno vinculado muestra **Mensajes**
   (`kdeconnect-sms`), **Enviar archivo** (`--share`) y **Hacer sonar** (`--ring`).

### Navegación

Inicio → *Conectar mi celular* → vinculación (código de 6 dígitos / QR) → cuando
el celular se conecta, la app pasa sola a la pantalla de **Ver y manejar**; si el
celular se desconecta, vuelve al inicio. En cada pantalla hay un *← Inicio* /
*← Elegir otra forma*. En **Ver y manejar**, el botón *Notificaciones y
mensajes (KDE Connect)* lleva a la página de KDE Connect.

## Android: vincular

Hay dos formas. **La principal es el código de 6 dígitos**: en la prueba con
un Samsung Galaxy Z Fold5 (One UI) el lector del teléfono nunca aceptó el QR,
ni siquiera en blanco y negro con margen estándar (el teléfono no llegó a
publicar el servicio de vinculación), y con el código vinculó al primer
intento. Samsung es la marca más común en Argentina, así que la app abre con
el código y deja el QR como alternativa (*Usar código QR*).

### Código QR

Es el mismo protocolo que usa Android Studio para la depuración inalámbrica:

1. La app genera un nombre (`studio-xxxxxxxxxx`, el mismo formato que Android
   Studio, por si algún teléfono lo valida) y una contraseña al azar, y muestra
   el QR `WIFI:T:ADB;S:<nombre>;P:<contraseña>;;`.
2. En el celular: *Opciones de desarrollador → Depuración inalámbrica →
   Vincular dispositivo con código QR*. El teléfono publica por mDNS el
   servicio `_adb-tls-pairing._tcp` con ese nombre.
3. Un hilo en segundo plano consulta `adb mdns services` cada 2 s. Cuando
   aparece el nombre, ejecuta `adb pair <ip:puerto> <contraseña>`.
4. Ya vinculado, el teléfono publica `_adb-tls-connect._tcp` y `adb` se conecta
   solo. Si no lo hace, la app prueba `adb connect` con cada servicio anunciado
   (como mucho una vez cada 30 s por dirección). Espera 8 s desde que ve el
   anuncio: si se conectan los dos a la vez, el teléfono aparece duplicado en
   `adb devices` (pasó en la prueba).
5. Con el teléfono conectado, la app muestra su nombre comercial
   (`ro.product.marketname`, o marca + modelo), Wi-Fi o cable, la batería, y el
   botón **Ver y manejar mi celular** → `scrcpy -s <serie>`.

El QR está pensado para leerse desde un monitor: negro puro sobre blanco,
margen de 4 módulos (el que pide el estándar), corrección de errores baja (menos
módulos y más grandes) y cada módulo con un número entero de píxeles. La
primera versión (azul marino, margen de 2) la decodificaba una computadora pero
un Samsung no la reconocía.

### Código de 6 dígitos (principal)

En el teléfono:
*Vincular dispositivo con código de vinculación*. Mientras ese diálogo está
abierto, el teléfono publica `_adb-tls-pairing._tcp` con su propio nombre
(`adb-<serie>-…`). La app busca ese servicio y ejecuta
`adb pair <ip:puerto> <código>`: **el usuario escribe solo los 6 números**, sin
IP ni puerto.

El usuario hace dos cosas una sola vez: activar las opciones de desarrollador
y la depuración inalámbrica. La app explica las dos, con las variantes de
Samsung y Xiaomi. Las veces siguientes, si la depuración inalámbrica sigue
activa en esa red, el celular aparece solo al abrir la app.

**Con cable:** depuración USB + aceptar el permiso en el teléfono. Las reglas
de `android-udev` dan acceso al usuario sin grupos extra. Mientras el permiso no
se acepta, la app muestra "Aceptá «Permitir depuración USB»…".

Las claves de vinculación son las de siempre de adb (`~/.android/adbkey`).

**Búsqueda y plan B (1.4.2).** El buscador mDNS de adb tarda unos segundos en
arrancar y el teléfono repite su anuncio cada pocos segundos, así que la app
sigue buscando hasta **20 segundos** antes de decir "No encuentro el celular".
Si no aparece, muestra un campo extra **"Dirección IP y puerto"** (algunas
redes bloquean mDNS: Wi-Fi de invitados, aislamiento de clientes, algunos
routers):

1. Código + la IP:puerto que muestra el mismo diálogo del código →
   `adb pair <ip:puerto> <código>`.
2. Como mDNS está bloqueado, adb no encuentra solo el celular después: la app
   pide la IP:puerto de la pantalla principal de *Depuración inalámbrica*
   (otro puerto), **sin código** → `adb connect <ip:puerto>`.

Mensajes: "El código no coincide" solo si adb responde *Wrong password*;
cualquier otro error dice "No pude llegar al celular en …".

### Si algo falla

| Síntoma | Causa | Qué hacer |
|---|---|---|
| La cámara apunta al QR y no pasa nada | El lector del teléfono no acepta el código (visto en Samsung One UI) | Usar el código de 6 dígitos (la opción por defecto) |
| "No encuentro el celular" tras 20 s | La red bloquea mDNS, o celular y PC en redes distintas | Mismo Wi-Fi; si sigue, usar el campo IP y puerto que aparece |
| El teléfono dice "Vinculando…" y falla | Celular y PC en redes distintas, o red de invitados que aísla equipos | Misma red Wi-Fi, sin aislamiento de clientes |
| Se ve la pantalla pero no responde (Xiaomi) | MIUI/HyperOS bloquea la inyección de toques | Activar *Depuración USB (ajustes de seguridad)* |
| Se desconecta al cambiar de red | La depuración inalámbrica se apaga al cambiar de Wi-Fi | Volver a activarla; no hace falta vincular de nuevo |
| Android 10 o anterior | No existe la depuración inalámbrica | Usar cable |

Si `scrcpy` termina con error, la app muestra las líneas `ERROR` de su salida.

## Android: botones del teléfono conectado

| Botón | Qué hace |
|---|---|
| **Ver y manejar mi celular** | `scrcpy -s <serie>` |
| **Ver y pasar fotos** | Abre el visor de fotos (ver abajo) |
| **Enviar archivos al celular** | Selector de archivos → `adb push` a `/sdcard/Download/` |
| **Activar notificaciones en la computadora** | Configura KDE Connect de punta a punta (ver abajo). Desaparece cuando ya está activo y en su lugar queda **Mensajes** (`kdeconnect-sms`) |

### Visor de fotos

Antes copiaba toda la cámara sin preguntar. Ahora muestra las fotos y el
usuario elige:

- **Lista:** la galería del teléfono (MediaStore) con
  `content query --uri content://media/external/{images,video}/media`, de la
  más nueva a la más vieja. Carpetas: Cámara, Capturas de pantalla, WhatsApp
  (incluye `DCIM/WhatsApp`, donde la guarda Samsung) y Todas. En la prueba: 667
  de cámara (105 videos) en 6 s.
- **Miniaturas:** Android las entrega por adb
  (`exec-out content read --uri …/media/<id>/thumbnail`, unos 37 KB). Se piden
  en segundo plano y quedan en caché (`~/.cache/nandi-celular/thumbs`): no se
  baja ninguna foto completa para mirar. Los videos llevan ▶.
- **Elegir:** un clic marca o desmarca; *Elegir todas*. Las que ya están en la
  computadora (mismo nombre en `Imágenes/Celular`) llevan ✓.
- **Pasar las elegidas (N)** o **Pasar todas las nuevas (M)**, que antes
  confirma la cantidad y el tamaño. `adb pull -a` (conserva la fecha).
- **Doble clic:** trae esa foto o video a la caché y la abre con el visor
  predeterminado.

Las tareas largas corren en su propio hilo (`AdbWorker.run_job`): la lista de
dispositivos sigue actualizándose y los botones se desactivan hasta que
terminan.

El nombre que se muestra es el que el dueño ve en los ajustes del teléfono
(`settings get global device_name`, por ejemplo "Z Fold5 de Ana"). Samsung no
publica `ro.product.marketname`.

### KDE Connect sin buscar nada en el teléfono

KDE Connect es un sistema aparte de adb: necesita su app en el teléfono y su
propia vinculación. Por eso no aparecía aunque scrcpy funcionara. Como la PC ya
controla el teléfono por adb, *Activar notificaciones* hace todo:

1. Si falta la app (`org.kde.kdeconnect_tp`), abre su página de Play Store en el
   teléfono (`am start … market://details?id=…`) y espera hasta 10 minutos a
   que el usuario toque *Instalar*.
2. Otorga los permisos que pide KDE Connect: SMS, contactos, estado del
   teléfono, registro de llamadas y notificaciones (`pm grant`).
3. Le permite **leer notificaciones**: busca su `NotificationListenerService`
   con `cmd package query-services` y lo habilita con
   `cmd notification allow_listener`. El componente real es
   `org.kde.kdeconnect.plugins.notifications.NotificationReceiver` (en
   minúsculas: por eso se busca y no se escribe a mano).
4. Abre la app en el teléfono, pide la vinculación desde la PC
   (`kdeconnect-cli --pair`) y el usuario toca *Aceptar*.

La app lo explica antes, en *Para tener en cuenta*. "Notificaciones activas"
aparece solo si el teléfono está vinculado en KDE Connect **y** el permiso de
notificaciones está habilitado (`settings get secure
enabled_notification_listeners`). En la prueba, el teléfono estaba vinculado
pero sin ese permiso: KDE Connect "andaba" y no mostraba ninguna notificación.

El teléfono se reconoce en KDE Connect por el modelo (`SM-F946B`) o por el
nombre; si hay un solo dispositivo sin vincular, se usa ese.

## En el menú de inicio (como "Vínculo móvil" de Windows 11)

El celular está **a la derecha del menú de inicio**, en la misma ventana
(`nandios-menu`, ver [Menú de inicio](18-menu-inicio.md)): nombre, batería,
*Ver y manejar*, *Fotos*, *Enviar archivos*, *Mensajes*, notificaciones y
*Abrir Mi celular*.

- **Datos:** del módulo QML de KDE Connect (`DevicesModel`,
  `NotificationsModel`, batería y compartir). No necesita adb: funciona siempre
  que KDE Connect vea el teléfono, también después de reiniciar.
- **Accesos:** *Ver y manejar* ejecuta `nandi-celular --screen` (busca el
  teléfono por adb hasta 10 s y abre scrcpy sin pasar por la ventana
  principal); *Fotos*, `nandi-celular --photos` (el visor). Sin conexión adb,
  abre la ventana principal, que explica cómo conectar. *Enviar archivos* usa
  el complemento de compartir de KDE Connect y *Mensajes*, `kdeconnect-sms`.
- **Nombre:** KDE Connect conoce el teléfono por el modelo (`SM-F946B`). Cada
  vez que Mi celular se conecta, guarda `modelo<TAB>nombre` en
  `~/.local/state/nandi-celular/names`, y el menú muestra "Z Fold5 de Ana".
- **`PluginChecker`** (de KDE Connect) solo revisa los complementos al crearse;
  como el teléfono aparece después, se fuerza con
  `onDeviceChanged: pluginsChanged()`. Sin eso no había batería y *Enviar
  archivos* quedaba desactivado (pasó en la prueba).
- **Antes** fue un widget suelto al lado del botón de inicio
  (`org.nandios.micelular`, nandi-celular 1.3). No era lo pedido: en Windows se
  abre *junto con* el menú. Se reemplazó por el menú propio y la migración lo
  quita del panel.

## iPhone

- **Pantalla:** el botón *Empezar a recibir* arranca
  `uxplay -n "NandiOS (<hostname>)" -nh`. En el iPhone: *Centro de control →
  Duplicar pantalla* → ese nombre. Necesita `avahi-daemon`, que el instalador
  ya habilita. *Dejar de recibir* (o cerrar la app) detiene `uxplay`.
- **Fotos y archivos:** *Abrir el iPhone* abre Dolphin en `afc:/`. Con el
  cable conectado, el iPhone desbloqueado y *Confiar* aceptado, las fotos están
  en `DCIM`.

## Paquete `uxplay`

UxPlay no está en los repos oficiales de Arch (solo en AUR). Lo compila el CI
desde el código fuente, con dos diferencias respecto del PKGBUILD de AUR:

- **`-DNO_MARCH_NATIVE=ON`.** Por defecto UxPlay compila con
  `-march=native`. Compilado en el CI, eso ataría el binario al procesador del
  servidor de GitHub y en PCs más viejas cerraría con *Illegal instruction*.
- `arch=('x86_64')` (el de AUR dice `any` siendo un binario), sin acceso en el
  menú (lo abre Mi celular) y sin los scripts de baliza Bluetooth.

El actualizador diario lo sigue (`[uxplay]` en `updates/nvchecker.toml`).

## Firewall

`ufw` viene instalado pero **inactivo**. Si se activa, hay que abrir mDNS
(UDP 5353, ya permitido en las reglas base de ufw), KDE Connect
(1714–1764 TCP/UDP) y AirPlay (UxPlay usa 7000, 7001 y 7100 TCP y 6000, 6001 y
7011 UDP). La vinculación de Android sale de la PC hacia el teléfono, así que
no necesita puertos de entrada.

## Probar

```bash
nandi-celular                                    # en NandiOS
QT_QPA_PLATFORM=offscreen python nandi-celular.py   # sin pantalla
```

El job `verify` instala el paquete, comprueba que `uxplay` resuelva todas sus
bibliotecas y construye la ventana con el QR sin pantalla y sin arrancar adb
(`MiCelular(start_worker=False)`).

⚠️ La vinculación real necesita un teléfono: queda en la lista de pruebas
manuales (ver [roadmap](09-roadmap.md)).
