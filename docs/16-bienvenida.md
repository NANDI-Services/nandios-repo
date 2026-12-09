# 16 · App de bienvenida (`nandi-welcome`)

Python 3 + PySide6 (Qt 6), en un solo archivo: `packages/nandi-welcome/nandi-welcome.py`.
Se abre sola en el primer inicio de sesión y está en el menú como
**"Bienvenida a NandiOS"**.

## Contenido

| Sección | Qué ofrece |
|---|---|
| Encabezado | Isotipo, saludo y botón **Modo claro / Modo oscuro** |
| **Personalizá tu PC** (primera pestaña) | Apps elegidas al instalar llegando, con barras · lista *Tu PC está lista* que se tilda sola · Internet y Wi-Fi · Ver todo más grande o más chico · Estilo claro/oscuro · Fondo de pantalla (ver abajo) |
| **Primeros pasos** | Tienda de apps (UniGetUI) · Impresoras (`kcm_printer_manager`) y Escáner (Skanpage) · Mi celular (`nandi-celular`; si no está, KDE Connect) · Juegos (*Preparar la PC para juegos* o *Abrir Steam*) · Actualizar el sistema (Konsole con `sudo pacman -Syu`; antes, snap-pac guarda una instantánea) |
| **Guía rápida** | Recorrido de 13 capítulos, de lo más simple a lo más técnico (ver abajo) |
| **Soporte técnico NANDI** | Aclara que **el sistema es gratuito y la asistencia remota es un servicio arancelado**, no incluido. Botón principal "Solicitar asistencia en nandi.com.ar" y secundario "Abrir RustDesk" (para cuando la sesión ya está coordinada) |
| **Quiénes somos** | Presenta a NANDI Services (ciberseguridad, infraestructura y soluciones IT para empresas y hogares), qué es NandiOS para NANDI, su misión, los servicios para casa y empresa y los cuatro pilares de trabajo. Botones: "Conocenos en nandi.com.ar" (abre /sobre-nosotros), "Escribinos por WhatsApp" y "LinkedIn" |
| Sesión live | Aviso "Estás usando NandiOS sin instalar" con el botón **Instalar NandiOS** |
| Pie | Casilla **"Iniciar automáticamente al encender"** |

## Estética y voz

- Fondo Deep Navy `#152331`, tarjetas Navy Lifted `#1A2B3C` con borde Navy
  Border `#2B3B4B`. Botón principal en Warm Gold `#C18E3A` con texto Deep Navy;
  al pasar el mouse, Deep Gold `#9E732E`. Texto secundario en Muted Steel `#A0AEC0`.
- Títulos en JetBrains Mono y textos en IBM Plex Sans.
- Sin sombras ni glow. El hover solo cambia el borde a `rgba(193,142,58,0.30)`,
  como las cards del sitio.
- Voz: español de Argentina, sobria y directa, sin signos de exclamación.
- La app usa siempre los colores de la marca, sin importar el modo elegido para
  el escritorio.

## Modo claro / oscuro

`plasma-apply-colorscheme NandiDark|NandiLight` y
`/usr/lib/plasma-changeicons Papirus-Nandi-Dark|Papirus-Nandi`, para que los
íconos acompañen. El botón detecta el modo actual leyendo `ColorScheme` de
`kdeglobals`.

## Inicio automático

- `/etc/xdg/autostart/nandi-welcome.desktop`: activo por defecto para todos los
  usuarios.
- La casilla escribe `~/.config/autostart/nandi-welcome.desktop` con
  `Hidden=true` (apagado) o `Hidden=false` (encendido). Ese archivo de usuario
  tiene prioridad sobre el de sistema.

## Lanzar programas

Cada botón ejecuta el programa con `QProcess.startDetached`. Si no está
instalado (por ejemplo, el usuario destildó RustDesk al instalar), avisa
"No se encontró «rustdesk». Podés instalarlo desde la Tienda de apps".

## Probar

```bash
nandi-welcome                                   # en NandiOS
QT_QPA_PLATFORM=offscreen python nandi-welcome.py   # sin pantalla (CI)
```

El job `verify` instala el paquete y construye la ventana completa sin pantalla.

## Guía rápida (1.3.4)

"Diez minutos para sentirte en casa": capítulos ordenados **de lo más
simple a lo más complejo**, en tres partes. Cada capítulo es una tarjeta con
número, ícono, título y una frase; al tocarla se abre con pasos cortos y un
botón para probarlo en el momento. El primero viene abierto para mostrar
cómo funciona.

| Parte | Capítulos (botón) |
|---|---|
| **Lo básico** | 1 El menú de inicio · 2 Tus archivos (*Abrir mis archivos*) · 3 Atajos de teclado · 4 Instalar programas, incluido qué pasa con un `.exe` (*Abrir la Tienda*) |
| **Tu día a día** | 5 Word, Excel y PowerPoint (*Abrir WordCraft*) · 6 Mi celular, con lo del mismo Wi-Fi o cable (*Abrir Mi celular*) · 7 Imprimir y escanear (*Impresoras*) · 8 Juegos (*Modo juegos*) |
| **Para cuidar la PC** | Seguridad (antivirus, firewall, navegación protegida; *Abrir Seguridad*) · 9 Actualizaciones: solas, de NandiOS y del sistema (Arch), *Deshacer* (*Abrir NandiOS Update*) · 10 Copias de seguridad (*Configurar copias*) · 11 ¿Algo no anda? (*Mi PC anda mal*) · 12 Si la computadora no arranca bien (instantáneas desde el menú de arranque) |

El contenido está en la lista `GUIDE` de `nandi-welcome.py`: para sumar un
capítulo se agrega una tupla `(ícono, título, frase, cuerpo HTML, texto del
botón, comando)`.

**Ícono en el escritorio:** `nandios-desktop-setup` (`nandios-branding`
1.4.2) pone *Bienvenida a NandiOS* primero entre los íconos. A los usuarios
que ya tenían NandiOS les aparece en el próximo inicio de sesión (cada ícono
se pone una sola vez: si lo borran, no vuelve).

## Soporte remoto con RustDesk (1.3.5, `nandios-tools` 1.3.3, `rustdesk-bin` pkgrel 2)

Visto en la primera PC real: RustDesk avisaba que Wayland es experimental y
el técnico **no podía conectarse**.

- **Causa:** `rustdesk.service` estaba apagado. Sin ese servicio RustDesk no
  acepta conexiones, ni en Wayland ni en X11.
- **X11 no es opción:** Plasma 6.8 ya no trae sesión X11. Probado que en
  Wayland funciona: VM 901 → VM 900, se ve la pantalla. Del lado de la PC
  asistida aparece la ventana de KDE **"Se ha solicitado compartir la
  pantalla"**: hay que tildar la pantalla y tocar *Compartir*. Viene tildado
  *Permitir … sin solicitarlo la próxima vez*.
- **Servicio a demanda, no siempre prendido:** con el servicio prendido todo
  el tiempo la PC quedaría alcanzable desde afuera aunque nadie haya pedido
  soporte. `nandios-soporte` (en `nandios-tools`):
  1. `pkexec /usr/lib/nandios/nandios-support-helper start` (polkit
     `org.nandios.support`: sin contraseña para quien está sentado en la PC;
     el ayudante solo sabe `start` y `stop` de `rustdesk.service`),
  2. abre RustDesk,
  3. espera a que se cierren **todas** sus ventanas (la principal y la de la
     sesión en curso, `--cm`) y hace `stop`.
  El acceso del menú de RustDesk (`rustdesk-bin`) y el botón *Abrir RustDesk*
  de la Bienvenida corren `nandios-soporte`. El `.install` de `rustdesk-bin`
  ya no sugiere `systemctl enable`.
- Probado en la VM 900: antes `inactive` → al abrir `active` (sin contraseña)
  → al cerrar todo, `inactive` y sin procesos de RustDesk.
- La pestaña de soporte explica los pasos: ID + contraseña de un solo uso,
  tildar la pantalla y *Compartir*, cerrar RustDesk al terminar, e ignorar el
  aviso de Wayland.

**Elegir bien la pantalla (`nandios-tools` 1.3.4, `nandi-welcome` 1.3.6).** En
la ventana de KDE hay tres opciones; si se elige *Compartir pantalla virtual*
el técnico ve solo el fondo (es una pantalla nueva y vacía). RustDesk guarda
la elección en `~/.config/rustdesk/RustDesk_local.toml`
(`wayland-restore-token`); `nandios-soporte` borra esa línea al empezar cada
sesión de soporte, así siempre se vuelve a preguntar. La pestaña de soporte
dice que hay que tildar la primera opción (la miniatura del escritorio).

**Servidores públicos de RustDesk:** desde fines de 2026 exigen que **quien se
conecta** (el técnico) inicie sesión, gratis, con Google o GitHub ("The
connection is not allowed… requires users to log in"). La PC asistida no
necesita nada. Advierten que más adelante podrían pedirlo también a las PCs
asistidas y que el servidor público es para pruebas; la alternativa es un
servidor RustDesk propio de NANDI (pendiente de decisión).

**Seguridad (1.3.7):** tarjeta *Seguridad* en Primeros pasos (abre
`nandios-seguridad`) y capítulo *Seguridad* al principio de "Para cuidar la
PC" en la guía. Ver [24-seguridad](24-seguridad.md).

## Quiénes somos (1.3.11)

Cuarta pestaña, después de *Soporte técnico NANDI*. El texto sale del sitio
público nandi.com.ar (inicio, `/sobre-nosotros`, `/corporativo/servicios`),
leído el 2026-12-04, y no agrega datos que el sitio no tenga (no hay año de
fundación ni dirección). Si el sitio cambia, actualizar las constantes
`ABOUT_SERVICES`, `ABOUT_PILLARS` y los enlaces (`ABOUT_URL`, `WHATSAPP_URL`,
`LINKEDIN_URL`) en `nandi-welcome.py`.

- Tarjeta de presentación: qué es NANDI Services, quiénes la fundaron (tres
  padres de familia; texto de los fundadores, no del sitio), qué es NandiOS para NANDI
  y la misión.
- Dos tarjetas de servicios: *Para tu casa* y *Para empresas*.
- *Cómo trabajamos*: enfoque en producción, seguridad integrada, soporte con
  criterio técnico, soluciones a medida.
- Botones que abren el navegador: sitio, WhatsApp y LinkedIn.

**WhatsApp directo al chat (1.3.13):** el botón *Escribinos por WhatsApp* ya
no usa `wa.me`, que mostraba una página intermedia ("Abrir app" / "WhatsApp
Web") y después de escanear el código abría WhatsApp sin el chat. Ahora abre
`https://web.whatsapp.com/send?phone=...` con un mensaje listo ("Hola NANDI,
les escribo desde NandiOS."):

- si está instalada la app web **WhatsApp** de NandiOS
  (`nandios-webapp-whatsapp`), se abre ahí con `nandios-webapp whatsapp URL`:
  usa el mismo perfil, ya vinculado, y el chat aparece directo;
- si no, se abre en el navegador predeterminado; la primera vez pide escanear
  el código y después muestra el chat.

## Personalizá tu PC (1.4.0)

Primera pestaña: todo lo que una PC nueva necesita, en un solo lugar y con
los mismos estilos (tarjetas Navy Lifted, Warm Gold como único acento).

1. **Tus apps.** Se muestra solo mientras llegan las apps que se eligieron
   en el instalador, o ya terminadas en esa misma sesión. Lleva una barra
   total y una por app, y lee `/run/nandios/firstboot-apps.json` cada 0,7 s.
   Sin internet muestra **Conectar a Wi-Fi**. Detalle en
   [15-instalador](15-instalador.md) (apps del primer arranque).
2. **Tu PC está lista** (no aparece en la sesión en vivo, 1.4.1). Una lista que se tilda sola; se revisa cada 5 s, en
   segundo plano. Al lado de lo que falta hay un botón.

   | Punto | Se tilda cuando | Botón |
   |---|---|---|
   | Conectada a internet | `nmcli general` dice `full` | Conectar a Wi-Fi (baja hasta el panel) |
   | Tus apps instaladas | no quedan listas en `/var/lib/nandios/firstboot-*` | — |
   | Actualizaciones al día | `/var/lib/nandios-update/state` dice `result=ok` o `uptodate` | Abrir NandiOS Update |
   | Celular vinculado | hay dispositivos en `~/.config/kdeconnect/trusted_devices` | Vincular mi celular |
   | Copias de seguridad | `~/.config/nandios-backup.conf` tiene `uuid=` | Configurar copias |
   | Impresora (si tenés una) | `lpstat -v` lista alguna | Agregar impresora |

3. **Internet y Wi-Fi.**
   - Estado: conectada a tal red, por cable, Wi-Fi apagado (con botón
     **Encender el Wi-Fi**) o "Esta PC no tiene Wi-Fi".
   - Hasta 12 redes, de la más fuerte a la más débil, con barritas de
     señal y si tienen contraseña.
   - **Conectar:** una red ya guardada se conecta directo; una nueva pide la
     contraseña en una ventana propia ("Suele estar en una etiqueta abajo o
     atrás del módem", con *Mostrar la contraseña*).
   - Si la contraseña es incorrecta se borra el perfil que se creó, para no
     dejar uno roto.
   - **Más opciones** abre la configuración de red de Plasma (redes ocultas,
     VPN).
   - Usa `nmcli`, que el usuario de la sesión puede usar sin contraseña
     (polkit de NetworkManager).
4. **Ver todo más grande o más chico.**
   - Cinco botones: Más chico 90 %, Normal 100 %, Grande 125 %, Más grande
     150 % y Enorme 175 %.
   - Usa `kscreen-doctor output.<pantalla>.scale.<valor>` en todas las
     pantallas encendidas. En Wayland se aplica al instante.
   - El botón marcado es la escala actual (`kscreen-doctor -j`).
5. **Estilo.** Dos vistas previas dibujadas (un escritorio en miniatura) para
   *Modo oscuro* y *Modo claro*; un clic aplica el esquema, igual que el
   botón del encabezado, y los dos quedan sincronizados.
6. **Fondo de pantalla.**
   - Galería con miniaturas (en caché en `~/.cache/nandi-welcome/thumbs`,
     cargadas en segundo plano), en dos grupos:
     - **Fondos NANDI:** el original y 7 nuevos, ver
       [14-branding](14-branding.md);
     - **Arch Linux y KDE:** los de `archlinux-wallpaper`
       (`/usr/share/backgrounds/archlinux`) y cualquier otro paquete de
       fondos de `/usr/share/wallpapers`.
   - Un clic lo aplica al escritorio (`plasma-apply-wallpaperimage`) y a la
     pantalla de bloqueo (`kscreenlockerrc`). La pantalla de inicio de sesión
     mantiene el fondo de NandiOS.
   - El fondo actual se marca con borde dorado.
   - **Usar una foto mía…** abre un selector en la carpeta Imágenes.
   - Los fondos KDE extra (`plasma-workspace-wallpapers`) no se incluyen:
     pesan 294 MB.

**Probado en la VM (2026-12-04):** barras de pacman y Flatpak, espera sin
red y arranque solo al reconectar, escala 125 % y vuelta a 100 %, fondo
*NANDI Circuito* aplicado, galería con los fondos de Arch.

## Saltear pasos y Centro de control (`nandi-welcome` 1.6.0)

Pedido (2026-12-09): los pasos de «Tu PC está lista» que no aplican (sin
impresora, sin vincular el celular) quedaban incompletos para siempre, y para el
día a día la Bienvenida era demasiado: hacía falta un lugar aparte.

- **Saltear:** cada paso pendiente (menos *apps*, que llegan solas) tiene un
  botón **Saltear**. Un paso salteado cuenta como hecho (marca «–») y se puede
  **Deshacer**. Se guarda en `~/.local/state/nandios/welcome.json`.
- **Se pliega solo:** con todo hecho o salteado, la tarjeta queda en una línea
  («✔ Tu PC está lista», con *Ver pasos*) y apaga **una vez** el inicio
  automático de la Bienvenida, avisándolo. En el próximo arranque, si todo está
  hecho o salteado, `nandi-welcome --autostart` ni se abre (el checkbox del pie
  sigue mandando).
- **La Bienvenida queda liviana:** *Personalizá tu PC*, *Guía rápida*, *Soporte
  técnico NANDI* y *Quiénes somos*. La pestaña «Primeros pasos» salió de acá.
- **Centro de control** (`nandi-welcome --centro`, entrada de menú
  `nandios-centro.desktop`): las tarjetas de uso diario —Centro de Programas, Mi
  celular, Mis VPN, Impresoras y escáner, Juegos, Cámara y micrófono, Seguridad,
  Actualizaciones, Copias de seguridad y «¿Algo no anda?»—, con botón para volver
  a la Bienvenida. Es la misma app con otra ventana (ícono propio en la barra).
  La Bienvenida tiene un botón dorado **Centro de control** arriba.


### Ícono junto al reloj y en el escritorio (`nandi-welcome` 1.7.0, `nandios-branding` 1.5.1)

Como Seguridad de Windows: el **isotipo de NANDI** aparece junto al reloj. Clic
abre el Centro de control; clic derecho trae atajos (Mi celular, Seguridad,
Actualizaciones, Programas, «¿Algo no anda?»). Arranca con
`/etc/xdg/autostart/nandi-welcome-tray.desktop` (`nandi-welcome --tray`), sin
servicio ni `.install`, así que llega con un update normal. La ventana se crea al
abrirla y se destruye al cerrarla: no queda nada trabajando en segundo plano
(solo el ícono). Además, `nandios-desktop-setup` copia **«Centro de control»** al
escritorio (una vez por usuario, como los demás íconos).
