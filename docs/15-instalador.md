# 15 · Instalador (Calamares)

Paquetes:

- **`calamares`:** compilado desde el código fuente oficial (Codeberg) en CI,
  a partir del PKGBUILD del AUR. Lo sigue el actualizador diario.
- **`nandios-calamares`:** configuración, branding, lista de apps y el módulo
  `nandiosapps`.

Los dos van **solo en la ISO**: al terminar, la instalación los quita del
sistema instalado.

## Modelo de instalación

```
ISO live (base + preinstalados + apps "por defecto" del catálogo)
   │ unpackfs: copia del sistema live → funciona SIN internet
   ▼
limpieza: saca lo exclusivo de la sesión live
   ▼
nandiosapps: desinstala los "por defecto" que el usuario destildó,
             instala los Flatpak elegidos (Chrome)
   ▼
packages (netinstall): baja e instala lo opcional que el usuario tildó
   ▼
initramfs (con Plymouth), GRUB (tema NandiOS, Windows en el menú)
```

**Por qué así:** sin internet igual queda un NandiOS completo, con todo lo de
fábrica. Con internet, el usuario elige libremente.

## Pasos que ve el usuario

1. **Bienvenida** (requisitos: 25 GB de disco, 2 GB de RAM; internet
   recomendado, no obligatorio)
2. **Ubicación** (por defecto, Buenos Aires)
3. **Teclado** (con `es_AR` y el resto de Latinoamérica propone el
   latinoamericano; Calamares elegía el de España y lo corrige
   `nandios-fs-names.patch`. Con un teclado en inglés hay que elegir «English (US)»)
4. **Disco** (por defecto: borrar disco con **btrfs**; también ext4,
   instalación al lado de Windows y particionado manual)
5. **Usuario** (sin contraseña de root: el primer usuario administra con `sudo`)
6. **Aplicaciones**: el catálogo agrupado, con lo "por defecto" tildado
7. **Resumen** → instalación (slideshow) → **Terminado** (reiniciar)

## Nombres de sistemas de archivos (kpmcore 26.12)

Desde kpmcore 26.12 los nombres para mostrar son `Btrfs`, `Linux swap`,
`FAT32`… Calamares 3.4.3 los usaba como identificadores y escribía un `fstab`
sin `/home`: la instalación decía «Todo bien» y después no se podía entrar al
escritorio. Nuestro paquete `calamares` lo corrige con
`nandios-fs-names.patch`, y `build-iso.sh` corta si la ISO no lo trae.

La prueba automática de la ISO solo arranca el sistema en vivo. **Antes de
anunciar una ISO hay que instalarla en una máquina virtual y entrar al
escritorio.**

## Aplicaciones (netinstall)

`packages/nandios-calamares/netinstall.yaml` y `default-apps.txt` **se
generan del catálogo**:

```bash
python3 scripts/catalog-netinstall.py catalog/nandios-apps.yaml packages/nandios-calamares
```

- Un grupo por cada grupo de `seleccionable` y una casilla por app. Las
  `por_defecto` vienen tildadas.
- Los textos que ve el usuario salen de `descripcion` en el catálogo. Si no
  hay, se muestra el nombre. Las `nota` son para mantenedores y nunca se
  muestran.
- Los Flatpak van como `flatpak:<id>`; los maneja `nandiosapps`, no pacman.
- **El CI falla si están desactualizados**. Después de regenerar: actualizar los
  checksums de `nandios-calamares` y subir su `pkgver`.

## Módulo `nandiosapps`

`/usr/lib/calamares/modules/nandiosapps/main.py`. Corre antes que `packages`:

1. Toma lo que el usuario tildó (`packageOperations` de netinstall).
2. **Desinstala** las apps de `default-apps.txt` que quedaron destildadas.
3. **Flatpak** (Chrome): los saca de la lista de pacman y los deja para el
   **primer arranque**. Desde 2026-12-04 los instala el mismo servicio que
   las apps de pacman, con barras en la Bienvenida (ver "Apps del primer
   arranque" más abajo). No se instalan desde el instalador
   porque el Flatpak de Chrome descarga Chrome con un script (`apply_extra`)
   que no puede correr dentro del chroot. Probado: falla ahí y funciona al
   primer arranque.
4. **Red de seguridad** (desde `nandios-calamares` 1.0.1-7): escribe todas las
   apps de pacman tildadas en `/var/lib/nandios/firstboot-packages` y habilita
   `nandios-firstboot-packages.service` (en `nandios-defaults`). El módulo
   `packages` tiene `skip_if_no_internet: true` y los grupos son
   `critical: false`: sin internet, o con una red que se corta, **saltea las
   apps sin avisar**. Visto en una PC real: *Modo juegos* tildado y no
   instalado. En el primer arranque con internet el servicio:
   - espera si otro pacman está corriendo (NandiOS Update),
   - si falta algo: `pacman -Syu`, después `pacman -S --needed` de lo que
     falta **y sigue existiendo** en los repos (un paquete renombrado no
     traba el resto), y `nandios-drivers`,
   - borra la lista. Si falla, reintenta cada 2 minutos
     (`Restart=on-failure`, sin límite).

   Si el instalador sí pudo instalar todo, el servicio no encuentra nada que
   hacer y solo borra la lista.
5. Seguridad: si no encuentra la marca de netinstall (`nandios-release`, en un
   grupo oculto y siempre tildado), **no desinstala nada**.

## Limpieza (`/usr/lib/nandios/installer/cleanup`)

Corre dentro del sistema nuevo:

- Copia el kernel a `/boot`. archiso saca `/boot` de la imagen live; el kernel
  está en `/usr/lib/modules/<versión>/vmlinuz`. Se copia con
  `cp --sparse=never --reflink=never`: la copia del sistema (`rsync --sparse`)
  deja los últimos 512 bytes del kernel como un hueco que btrfs no registra
  (`NO_HOLES`). Linux lo lee bien, pero el lector btrfs de GRUB no ("premature
  end of file") y el sistema no arranca. Lo encontró la primera instalación de
  prueba.
- Borra lo exclusivo de la sesión live: `sudo` sin contraseña, regla de polkit,
  autologin, `kxkbrc` latam fijo, servicios de la ISO, hooks de archiso.
- Regenera el keyring de pacman, que en el live vive en memoria.
- Quita `calamares`, `nandios-calamares` y `mkinitcpio-archiso`.
- **Snapper** se configura en un paso aparte (`shellprocess@finalize`),
  **después** de instalar las apps, así la instalación no deja decenas de
  instantáneas. En btrfs crea la config `root`: instantáneas en cada
  actualización (snap-pac), sin instantáneas por hora, con un máximo de 10.
  `grub-btrfsd` (necesita `inotify-tools`) las agrega al menú de GRUB.

## Disco (btrfs)

Subvolúmenes `@`, `@home`, `@cache`, `@log` y `@swap`, con `compress=zstd:1` y
`noatime`. Es el esquema que esperan snapper y grub-btrfs. Swap: zram (de
`nandios-defaults`); el archivo de swap se ofrece solo para hibernar.

## Arranque del sistema instalado

- `initcpiocfg`: initramfs basado en systemd; agrega `kms` y `plymouth` solos,
  porque el tema está instalado.
- `grubcfg`: `quiet splash`, `GRUB_THEME` de NandiOS (terminal gráfica),
  `os-prober` activo (Windows en el menú). No usa `GRUB_DEFAULT=saved`: GRUB
  no puede escribir su archivo de entorno en btrfs y frenaba cada arranque con
  "sparse file not allowed". `GRUB_DISABLE_BOOTNEXT=true` oculta las entradas
  propias del firmware (DVD, discos, BootManager); queda "UEFI Firmware
  Settings" para entrar al BIOS.
- `bootloader`: GRUB en BIOS y UEFI (id `NandiOS`, más la ruta de respaldo
  `EFI/BOOT/BOOTX64.EFI`).

## En la ISO

- Acceso **"Instalar NandiOS"** en el escritorio live.
- El usuario `live` no tiene contraseña. Una regla de polkit, solo de la ISO,
  le permite abrir el instalador sin que se la pida.
- Checklist de prueba: `nandios-iso/docs/02-compilar-y-probar.md`.

## Paso "Oficina" (`nandios-calamares` 1.0.1-10, `calamares` 3.4.2-4)

Entre *Usuarios* y la selección de apps hay una página **Oficina**
(`packagechooser@oficina`, `packagechooser-oficina.conf`, método `packages`):
LibreOffice (recomendado, preseleccionado), Apps Craft (del proyecto ArtCraft)
o Ninguna por ahora; con imagen propia de NandiOS y la licencia de cada
opción. Nada de eso viene en la ISO: se baja durante la instalación
(`nandiosapps` lo anota también para el primer arranque si no hubo internet).
`calamares` se compila ahora **con** el módulo `packagechooser`. En el
catálogo esas apps tienen `modo: eleccion` y `catalog-netinstall.py` las
saltea. Por qué: [28-distribucion](28-distribucion.md).

## Fallas en una PC real (2026-12-03, `nandios-calamares` 1.0.1-13)

En la PC de pruebas (disco Patriot P210 con una instalación anterior) aparecieron
dos errores:

1. **"pacman -Sy devolvió el código de error 1" (Error del gestor de
   paquetes).** El módulo `packages` de Calamares **corta toda la
   instalación** si no puede bajar la lista de paquetes. Ahora ese módulo no
   está en la secuencia: `nandiosapps` anota las apps elegidas para el primer
   arranque y después **intenta** instalarlas (3 intentos de `pacman -Sy`,
   todas juntas y si falla una por una). Si la red falla, la instalación
   termina igual y las apps llegan en el primer arranque con internet.
   **Causa real (reproducida en la VM, 1.0.1-14):** desde que la ISO trae
   *Navegación protegida*, `/etc/resolv.conf` de la sesión en vivo es un
   enlace al stub de `systemd-resolved`. El módulo `networkcfg` copia ese
   **enlace** a la instalación, pero ahí `/run` está vacío: dentro del
   instalador no se resolvía ningún nombre ("Could not resolve host") y
   fallaba toda descarga, en cualquier PC. `nandiosapps` ahora deja un
   `resolv.conf` común (copia del de la sesión en vivo) durante la
   instalación, y el último comando de `shellprocess-finalize` vuelve a poner
   el enlace.
2. **"No pudo crear una tabla de particiones".** Es consecuencia del error 1
   (reproducido en la VM, 1.0.1-16): pacman deja un `gpg-agent` corriendo
   *dentro* de la instalación fallida; Calamares desmonta "en diferido" y ese
   proceso mantiene vivo el btrfs del disco. Al reintentar sin reiniciar,
   `sfdisk` dice "Este disco está actualmente en uso". Ahora:
   - el primer paso de la instalación es `shellprocess@freedisks`
     (`/usr/lib/nandios/installer/free-disks`): detiene gpg-agent, dirmngr,
     keyboxd, pacman... que corran desde otra raíz que no sea la sesión en
     vivo;
   - `nandiosapps` y el final de `shellprocess-finalize` cierran el agente
     de la instalación (`gpgconf --kill all`).

## Casillas en las preguntas de "varias" (`calamares` 3.4.2-5)

En las páginas donde se pueden elegir varias apps (Comunicación, IA,
Creación, Herramientas), Calamares original obliga a usar **Ctrl+clic**.
Nuestro paquete `calamares` aplica `nandios-packagechooser-checkboxes.patch`:

- cada app muestra una **casilla**; **un clic la marca o la desmarca**;
- la fila "ninguna" no aparece (no marcar nada ya es "ninguna"); su texto
  queda como introducción de la página ("Marcá las que quieras...");
- las páginas de una sola respuesta no cambian.

El parche se publica junto al código fuente en
`https://repo.rettercorp.com/sources/` (GPL; `build-repo.sh` sube todo
`*.patch` del paquete).

## Apps del primer arranque, visibles y con barras (`nandios-defaults` 1.5.0, `nandios-calamares` 1.0.1-17, `nandi-welcome` 1.4.0)

**Problema (2026-12-04, PC real):** se instaló sin internet; al conectar en el
primer arranque, *"no vi si se estaba instalando todo lo que había pedido"*.
El servicio trabajaba en silencio.

**Cómo funciona ahora:**

1. El instalador (`nandiosapps`) deja en `/var/lib/nandios`:
   - `firstboot-packages` (pacman) y `firstboot-flatpaks` (Flathub), como antes;
   - `firstboot-apps.json`: las apps elegidas **con su nombre** ("LibreOffice",
     no `libreoffice-fresh-es`). Sale de `pasos/apps.json`, que
     `scripts/catalog-installer.py` genera del catálogo y el paquete instala en
     `/usr/share/nandios/installer-apps.json`.
   Habilita **un solo servicio**, `nandios-firstboot-packages.service`, para
   las dos listas. La unidad aparte de Flatpak que escribía el instalador ya no
   se usa.
2. `/usr/lib/nandios/nandios-firstboot-apps` (Python, root):
   - **espera internet** sin límite (prueba `repo.rettercorp.com` y
     `flathub.org`). Es `Type=simple` y no `oneshot`, así nunca traba el
     arranque;
   - espera si otro pacman está corriendo;
   - `pacman -Sy`, y si hay actualizaciones las instala primero (fila
     *Actualizaciones de NandiOS*): nunca una actualización parcial;
   - instala **app por app**. Si una falla, las demás siguen, y la que falló
     se reintenta a los 2 minutos (`Restart=on-failure`). Un paquete que ya no
     existe en los repos se saltea y queda anotado en el log;
   - después instala los Flatpak, también uno por uno;
   - escribe el estado en `/run/nandios/firstboot-apps.json` (`state`:
     `waiting` | `working` | `retry` | `done`, `message`, y por fila `name`,
     `state`, `progress` 0–1 y `detail`).
   - Log completo: `/var/log/nandios-firstboot-apps.log`.
   - **Dice por qué falló** (`nandios-defaults` 1.5.1). Lee la última salida
     de pacman o Flatpak y la traduce. La fila de la app muestra el motivo
     corto y el mensaje de arriba lo explica:

     | Motivo | En la fila | Se reconoce por |
     |---|---|---|
     | Disco lleno | No hay espacio en el disco | `No space left`, `not enough free disk space` |
     | Fecha de la PC mal | La fecha de la PC está mal | reloj antes de 2026, `certificate … not yet valid`/`expired` |
     | Red | Se cortó la conexión | `Could not resolve`, `timed out`, `failed retrieving file`… |
     | Flathub con problemas | Flathub no responde bien | `Unable to load summary`, `redirects hit maximum`… |
     | Firmas | Problema con las firmas | `invalid or corrupted package`, `keyring`… |
     | Ya no existe | Ya no está disponible | `Nothing matches`, `No remote refs found` |
     | Otro | No se pudo instalar | — |

     Si todas fallaron por lo mismo, el mensaje lo dice con una sola frase;
     por ejemplo: "Flathub, el servidor de donde bajan algunas apps, no está
     respondiendo bien. No es un problema de tu PC: se reintenta solo cada 2
     minutos." Nació el 2026-12-04, cuando Flathub devolvió un bucle de
     redirecciones durante horas y la Bienvenida solo decía "Falló".
3. **Progreso real:**
   - **pacman:** antes de instalar pide los tamaños (`pacman -Sp
     --print-format %f|%s`) y mide los bytes que van llegando a la caché
     (`/var/cache/pacman/pkg/download-*/<archivo>.part`). La descarga ocupa el
     85 % de la barra; la instalación, el 15 % restante, contando las líneas
     `(i/n) installing` de pacman. El texto muestra "Descargando… 67 MB de
     80 MB".
   - **Flatpak:** se corre en una pseudo-terminal, que es como Flatpak muestra
     su avance, y se leen "Installing i/n…" y el porcentaje.
4. La **Bienvenida** lo muestra arriba de todo en *Personalizá tu PC*: una
   barra total y una barra por app, con su estado (En espera, Descargando…,
   Instalando…, ✔ Instalada, o el motivo del fallo; se reintenta solo). Sin internet dice
   "Conectate a internet para descargar las apps que elegiste" y ofrece
   **Conectar a Wi-Fi**.
   - Si se cierra la Bienvenida mientras se instala, se abre sola una ventana
     chica, *Instalando tus apps*, con lo mismo.
   - Si la persona desactivó el inicio automático de la Bienvenida, esa
     ventana chica aparece al iniciar sesión (`/etc/xdg/autostart/nandi-welcome-apps.desktop`,
     `nandi-welcome --apps-at-login`, que no hace nada si no hay apps
     pendientes).

**Probado en la VM (2026-12-04):**
- pacman con descarga real: Krita, "Descargando… 67 MB de 80 MB";
- Flatpak: VLC, de 20 % a 100 %;
- sin red: queda en "Esperando internet" con el botón Wi-Fi. Al reconectar la
  placa empieza solo, instala GNOME Minas y termina en "✔ Tus apps están
  listas";
- la lista *Tu PC está lista* tilda "Tus apps instaladas" al terminar.

## Nada preseleccionado y nunca una actualización parcial (`nandios-calamares` 1.0.1-18)

- La pantalla de particiones no trae ninguna opción marcada
  (`initialPartitioningChoice: none`): borrar el disco hay que elegirlo.
- Antes de instalar las apps elegidas, `nandiosapps` actualiza los llaveros y
  todo el sistema (`pacman -Su`). Si eso falla, no instala nada y queda para el
  primer arranque.
- `nandios-drivers` usa `pacman -Syu`: un driver de NVIDIA más nuevo que el
  kernel instalado deja la pantalla en negro.

Vale para las ISO armadas después del 15-12-2026. Falta probarlo en una PC real.
