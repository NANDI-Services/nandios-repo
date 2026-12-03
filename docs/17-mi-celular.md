# 17 · Mi celular (`nandi-celular`)

App para **ver y manejar el celular desde la computadora**, al estilo de la
duplicación de iPhone en Mac. Python 3 + PySide6, en un solo archivo:
`packages/nandi-celular/nandi-celular.py`. Está en el menú como **"Mi celular"**
y en la bienvenida (tarjeta *Mi celular*).

## Qué se puede hacer

| Teléfono | Qué ofrece | Con qué |
|---|---|---|
| Android 11+ | Ver la pantalla y manejarla con mouse y teclado, con sonido, copiar/pegar y arrastrar archivos | `scrcpy` + `adb` (`android-tools`) |
| Android (cualquiera) | Notificaciones, SMS y archivos por Wi-Fi | KDE Connect (ya preinstalado) |
| iPhone / iPad | Ver la pantalla en la PC (AirPlay) | `uxplay` (compilado en `[nandios]`) |
| iPhone / iPad | Fotos y archivos por cable | Dolphin con `afc:/` (`kio-extras` + `libimobiledevice` + `usbmuxd`) |

**Límite de iPhone:** Apple solo permite controlar un iPhone desde una Mac. La
app lo dice tal cual; no se promete lo que no se puede hacer.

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

### Si algo falla

| Síntoma | Causa | Qué hacer |
|---|---|---|
| La cámara apunta al QR y no pasa nada | El lector del teléfono no acepta el código (visto en Samsung One UI) | Usar el código de 6 dígitos (la opción por defecto) |
| El teléfono dice "Vinculando…" y falla | Celular y PC en redes distintas, o red de invitados que aísla equipos | Misma red Wi-Fi, sin aislamiento de clientes |
| Se ve la pantalla pero no responde (Xiaomi) | MIUI/HyperOS bloquea la inyección de toques | Activar *Depuración USB (ajustes de seguridad)* |
| Se desconecta al cambiar de red | La depuración inalámbrica se apaga al cambiar de Wi-Fi | Volver a activarla; no hace falta vincular de nuevo |
| Android 10 o anterior | No existe la depuración inalámbrica | Usar cable |

Si `scrcpy` termina con error, la app muestra las líneas `ERROR` de su salida.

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
