# 12 · Ajustes de fábrica (`nandios-defaults`)

Son los problemas que más aparecen cuando se usa Arch en una PC de hogar,
resueltos antes de que el usuario los vea. Todo vive en un solo paquete,
`nandios-defaults`, preinstalado en NandiOS.

**Por qué un paquete y no ajustes sueltos en la ISO:** si mañana se mejora un
ajuste, llega a todas las PCs ya instaladas con una actualización normal. Lo
que se configura una sola vez dentro de la ISO no se actualiza nunca más.

| # | Problema | Solución | Qué instala o configura |
|---|---|---|---|
| 1 | Notebook nueva sin sonido ni micrófono | Firmware de audio Intel/AMD (SOF) y perfiles UCM | `sof-firmware`, `alsa-ucm-conf` |
| 2 | La PC se congela con muchas pestañas | Swap comprimido en RAM (zram) | `zram-generator` + `/usr/lib/systemd/zram-generator.conf` + `/usr/lib/sysctl.d/99-nandios-zram.conf` |
| 3 | "Disco lleno" a los meses | Limpieza semanal de la caché de pacman | `pacman-contrib` + `paccache.timer` habilitado |
| 4 | La batería dura poco | Perfiles Ahorro / Equilibrado / Rendimiento | `power-profiles-daemon` habilitado (se integra con el control de batería de Plasma) |
| 5 | Pantalla negra al compartir en Meet/Zoom/Discord | Portales de escritorio para Wayland | `xdg-desktop-portal-kde`, `xdg-desktop-portal-gtk` |
| 6 | Bloq Num apagado al prender | Encendido en el login y en la sesión | `/usr/lib/sddm/sddm.conf.d/nandios.conf` (`Numlock=on`) y `/etc/xdg/kcminputrc` (`NumLock=0`) |
| 8 | Ctrl+Shift+Esc no abre nada | Abre Mission Center, como el Administrador de tareas | `/usr/share/kglobalaccel/nandios-taskmanager.desktop` |
| 7 | Reloj corrido 3 h en dual boot con Windows | Si hay Windows, el reloj de hardware pasa a hora local | `nandios-rtc-dualboot.service` (una sola vez, en el primer arranque) + `os-prober` |
| 9 | "Impresoras" pide instalar `system-config-printer` a mano | Todo lo necesario para agregar impresoras al primer clic, con la contraseña del usuario, y drivers comunes | `system-config-printer`, `cups-pk-helper`, `cups-filters`, `ghostscript`, `gutenprint` (Epson/Canon), `foomatic-db(-engine)`, `hplip` (HP), `ipp-usb` (USB sin driver), `sane-airscan` (escáneres de red) |
| 11 | Placa NVIDIA sin su driver | El instalador pone `nvidia-open` si la placa lo soporta | `/usr/lib/nandios/nandios-drivers` (ver [Juegos y drivers](19-juegos.md)) |
| 13 | Actualizar con terminal; `.exe` que no hacen nada; "la PC anda mal" | NandiOS Update, ayudante de `.exe`, Mi PC anda mal | `nandios-tools` (dependencia de `nandios-defaults`; ver docs 20 a 22) |
| 14 | "Conectado, sin internet" o Wi-Fi de hotel que no abre la página de acceso | Verificación de conectividad de NetworkManager | `/usr/lib/NetworkManager/conf.d/20-nandios-connectivity.conf` |
| 12 | "Quiero jugar" | Un botón deja todo listo | `nandios-gaming-setup` → `nandios-gaming` |
| 10 | Un `.docx` o `.xlsx` no se abre con nada útil | Office y PDF se abren con la suite ArtCraft | `/etc/xdg/mimeapps.list` |
| 18 | Chrome no se pudo instalar (Flathub caído) y la PC queda sin navegador; WhatsApp se abre en el editor de texto | Siempre hay un navegador de respaldo que no depende de Flathub | `chromium` (repos de Arch, viene en la ISO) + navegadores en `/etc/xdg/mimeapps.list` |

Además se habilita `systemd-timesyncd`, para que la hora se sincronice por
internet.

## Detalles

### 2 · zram

- Tamaño: `min(ram, 8192)` MB, comprimido con `zstd` (mismo criterio que
  Fedora). Como se comprime ~3:1, una PC de 4 GB rinde como si tuviera bastante
  más antes de llegar al límite.
- `vm.swappiness = 180` y demás valores recomendados por la Arch Wiki para swap
  sobre zram: el kernel prefiere comprimir antes que congelarse.
- No hace falta habilitar nada: el generador de systemd crea `/dev/zram0` en
  cada arranque. Se comprueba con `zramctl` o `swapon --show`.

### 3 · Caché de pacman

`paccache.timer` corre una vez por semana y deja las **3 últimas versiones** de
cada paquete. Eso alcanza para volver atrás si una actualización sale mal.

### 6 · Bloq Num

El archivo de SDDM se llama `nandios.conf` a propósito: SDDM lee los archivos
de `sddm.conf.d` en orden alfabético y gana el último. Así va después del
`default.conf` del propio SDDM, que trae `Numlock=none`. Cualquier ajuste del
usuario en `/etc/sddm.conf.d/` sigue teniendo prioridad.

En Plasma, `NumLock=0` significa "encendido" (1 = apagado, 2 = no tocar). Si el
usuario lo cambia en *Preferencias del sistema*, su configuración personal
manda.

### 7 · Reloj en dual boot

Windows guarda la hora del reloj de hardware en hora local y Linux en UTC.
Por eso, al volver de un sistema al otro, el reloj queda corrido 3 horas en
Argentina.

En el primer arranque, `nandios-rtc-dualboot`:

1. Busca Windows: primero `EFI/Microsoft/Boot/bootmgfw.efi` en la partición EFI
   y, si no lo encuentra, usa `os-prober`.
2. Si encuentra Windows, escribe `LOCAL` en `/etc/adjtime`. Es lo mismo que
   hace `timedatectl set-local-rtc 1`, pero sin depender de D-Bus en el
   arranque.
3. Deja la marca `/var/lib/nandios/rtc-dualboot.done` para no volver a correr.

Si Windows se instala después que NandiOS: `sudo rm /var/lib/nandios/rtc-dualboot.done`
y reiniciar.

La instalación (Calamares, etapa 3) también puede aplicarlo en el momento si
detecta Windows. Este servicio cubre el resto de los casos.

### 8 · Ctrl+Shift+Esc: administrador de tareas

Plasma registra como atajos globales predeterminados los `.desktop` de
`/usr/share/kglobalaccel/` que traen la clave `X-KDE-Shortcuts`. Es el mismo
mecanismo que usan Konsole (Ctrl+Alt+T) y Spectacle (Win+Shift+S).
`nandios-taskmanager.desktop` define `Ctrl+Shift+Esc` → `missioncenter`.

- Se revisó que Ctrl+Shift+Esc no lo use ningún otro componente de Plasma.
  El Monitor del sistema de KDE usa Meta+Esc.
- Aparece en *Preferencias del sistema → Atajos* como "Administrador de tareas
  (Mission Center)". El usuario puede cambiarlo.
- `mission-center` es dependencia opcional: la ISO lo preinstala (ver el
  catálogo). Sin él, el atajo no hace nada.
- ⚠️ No se puede probar en CI porque requiere una sesión de Plasma. Queda en la
  lista de pruebas de la ISO en máquina virtual.

### 9 · Impresoras al primer clic

El módulo *Impresoras* de Plasma (`print-manager`) depende de
`system-config-printer` para agregar impresoras. Sin él muestra: "Como esta
distribución no incluye PackageKit, no podemos proporcionar una opción de
instalación". Arch lo deja como opcional; NandiOS lo trae siempre.

- `cups-pk-helper` permite agregar y configurar impresoras con la contraseña
  del usuario (polkit), sin abrir una terminal.
- `cups.socket` y `avahi-daemon` los habilita el instalador
  (`services-systemd.conf`): las impresoras de red aparecen solas.
- Al ser dependencias de `nandios-defaults`, también llegan a las PCs ya
  instaladas con la próxima actualización.

## Identidad del sistema (`nandios-release`)

Paquete aparte de `nandios-defaults`. `/usr/lib/os-release` dice
`ID=nandios` e `ID_LIKE=arch`:

- **`ID_LIKE=arch`** hace que el software que reconoce Arch (UniGetUI,
  instaladores, scripts) trate a NandiOS como Arch. Sin esto, UniGetUI no
  ofrece Pacman.
- El archivo pertenece al paquete `filesystem` de Arch, que lo reescribe en
  cada actualización. Un hook de pacman
  (`/usr/share/libalpm/hooks/nandios-os-release.hook`) vuelve a aplicar la
  versión NandiOS en el mismo momento.
- `LOGO=archlinux-logo` queda provisorio hasta que esté el logo del toro.
- `verify` lo prueba: instala `nandios-release`, reinstala `filesystem` y
  comprueba que la identidad se mantiene.

## Servicios y presets

Los servicios se habilitan con un **preset de systemd**
(`/usr/lib/systemd/system-preset/80-nandios.preset`):

```
enable paccache.timer
enable power-profiles-daemon.service
enable systemd-timesyncd.service
enable nandios-rtc-dualboot.service
```

- Se aplican **solo en la primera instalación** del paquete. Una actualización
  nunca vuelve a habilitar un servicio que el usuario apagó.
- `systemctl preset-all`, que corre al armar la ISO o el sistema instalado,
  también los respeta.

## Verificación

En cada publicación, el job `verify` instala `nandios-defaults` en un Arch
limpio y comprueba:

- que los 4 servicios queden habilitados,
- que los archivos de Bloq Num y zram estén en su lugar,
- que el detector de dual boot corra sin errores.

## Agregar un ajuste nuevo

1. El archivo o la dependencia nueva en `packages/nandios-defaults/`.
2. Subir `pkgver`.
3. Si el ajuste trae un servicio nuevo, sumarlo al preset **y** manejarlo en
   `post_upgrade` del `.install`, solo para el servicio nuevo. Si no, las PCs
   ya instaladas no lo habilitarían.
4. Documentarlo en esta página.

## Ctrl+Shift+Esc y Ctrl+Alt+Supr como en Windows (`nandios-tools` 1.4.0)

Visto en la PC real: **Ctrl+Shift+Esc no abría nada** y **Ctrl+Alt+Supr**
mostraba la pantalla de apagado de Plasma, sin Administrador de tareas.

- **Por qué no andaba Ctrl+Shift+Esc:** el archivo con el atajo estaba solo en
  `/usr/share/kglobalaccel/`. Plasma registra esos atajos **solo si existe la
  misma aplicación en `/usr/share/applications/`** (como Konsole y
  Spectacle). Ahora `nandios-taskmanager.desktop` ("Administrador de tareas",
  abre Mission Center, también aparece al buscarlo en el menú) está en
  `applications/` y un enlace en `kglobalaccel/`. Se pasó de
  `nandios-defaults` a `nandios-tools`.
- **Ctrl+Alt+Supr:** la pantalla de cierre de sesión de Plasma 6.8 viene
  compilada (no se puede cambiar desde el tema). NandiOS trae su propia
  pantalla, `nandios-ctrlaltdel`, como la de Windows: a pantalla completa,
  **Bloquear · Cambiar de usuario · Cerrar sesión · Cambiar la contraseña ·
  Administrador de tareas**, *Cancelar* (o Esc) y abajo a la derecha
  *Suspender · Reiniciar · Apagar*. Flechas y Enter para elegir. Cerrar
  sesión, reiniciar y apagar pasan por `org.kde.Shutdown` (Plasma pide a los
  programas que guarden); cambiar de usuario, por la pantalla de SDDM.
- **Sacarle Ctrl+Alt+Supr a Plasma:** usuarios nuevos, por
  `/etc/xdg/kglobalshortcutsrc` (`[ksmserver] Log Out=none,…`); usuarios que
  ya existían, `nandios-desktop-setup` (`nandios-branding` 1.4.3) una sola vez
  por D-Bus: `setForeignShortcut` deja sin tecla el "Log Out" de ksmserver y
  le da Ctrl+Alt+Supr (código Qt 218103815) a `nandios-ctrlaltdel.desktop`.
  Los atajos nuevos se toman al iniciar sesión.
- Probado en la VM 900: después de volver a entrar, Ctrl+Shift+Esc abre
  Mission Center; Ctrl+Alt+Supr muestra la pantalla nueva y flecha
  abajo ×4 + Enter abre el Administrador de tareas.

### Administrador de tareas listo de entrada (`nandios-defaults` 1.4.7)

Mission Center mostraba al abrirlo por primera vez un cartel de "configuración
adicional", y arrancaba en 600×400 con la barra lateral escondida.

- Su script de configuración hace tres cosas. NandiOS hace dos de fábrica:
  instala `nethogs` (red usada por cada programa) y `lm_sensors`
  (temperaturas). `nethogs` necesita capacidades de captura de red: un hook
  de pacman (`90-nandios-nethogs.hook` → `nandios-nethogs-caps`) se las da
  después de cada instalación o actualización, **solo para el grupo wheel**
  (`root:wheel`, 750), no para cualquier usuario local.
- La tercera **no** se hace a propósito: abrir a todos los usuarios los
  contadores de energía del CPU (`/sys/class/powercap/*/energy_uj`). Linux los
  restringió por PLATYPUS (CVE-2020-8694), un ataque que deduce claves
  midiendo el consumo. Mission Center simplemente no muestra el consumo del CPU.
- `90-nandios-missioncenter.gschema.override`: `first-time-running=false`
  (sin el cartel) y ventana de 1100×700 (barra lateral visible).
- `mission-center`, `nethogs` y `lm_sensors` pasan a ser dependencias de
  `nandios-defaults`, así llegan también a las PCs ya instaladas.

### 18 · Navegador de respaldo (`nandios-defaults` 1.5.1)

**Qué pasó (2026-12-04):** en una instalación real, Chrome (Flathub) no se
pudo instalar porque Flathub devolvía un bucle de redirecciones
(`[47] Number of redirects hit maximum amount` al pedir
`summaries/<hash>.idx.sig`; el servidor respondía `301` hacia la misma
dirección). La PC quedó **sin ningún navegador**: la Tienda tampoco servía
(también es Flathub) y WhatsApp, sin Chrome, terminaba en `xdg-open`, que sin
navegador abrió la página en Kate.

**Solución:**
- `chromium` es dependencia de `nandios-defaults`. Viene de los repos de Arch,
  está en la ISO y se instala con el sistema aunque no haya internet.
- `/etc/xdg/mimeapps.list` define el navegador para `http`, `https`,
  `text/html` y `application/xhtml+xml` en este orden: Chrome (Flathub o
  nativo), Firefox, Brave (Flathub o nativo), Chromium. Las entradas de
  navegadores no instalados se saltean, así gana el que eligió la persona y
  Chromium queda de respaldo. Lo que la persona elija después ("Navegador
  predeterminado" en Configuración) siempre manda.
- `nandios-webapp` (1.0.2) nunca vuelve a usar `xdg-open`: ver
  [Catálogo](10-catalogo.md#webapps).
- Si una app falla, la Bienvenida dice por qué: ver
  [Instalador](15-instalador.md).

