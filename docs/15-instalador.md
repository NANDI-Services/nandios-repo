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
3. **Teclado**
4. **Disco** (por defecto: borrar disco con **btrfs**; también ext4,
   instalación al lado de Windows y particionado manual)
5. **Usuario** (sin contraseña de root: el primer usuario administra con `sudo`)
6. **Aplicaciones**: el catálogo agrupado, con lo "por defecto" tildado
7. **Resumen** → instalación (slideshow) → **Terminado** (reiniciar)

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
3. **Flatpak**: los saca de la lista de pacman y los instala desde Flathub.
   Sin internet, deja `nandios-firstboot-flatpaks.service`, que los instala en
   el primer arranque con conexión y se reintenta cada minuto.
4. Seguridad: si no encuentra la marca de netinstall (`nandios-release`, en un
   grupo oculto y siempre tildado), **no desinstala nada**.

## Limpieza (`/usr/lib/nandios/installer/cleanup`)

Corre dentro del sistema nuevo:

- Copia el kernel a `/boot`. archiso saca `/boot` de la imagen live; el kernel
  está en `/usr/lib/modules/<versión>/vmlinuz`.
- Borra lo exclusivo de la sesión live: `sudo` sin contraseña, regla de polkit,
  autologin, `kxkbrc` latam fijo, servicios de la ISO, hooks de archiso.
- Regenera el keyring de pacman, que en el live vive en memoria.
- Quita `calamares`, `nandios-calamares` y `mkinitcpio-archiso`.
- En btrfs crea la config `root` de **snapper**: instantáneas en cada
  actualización (snap-pac), sin instantáneas por hora, con un máximo de 10.
  `grub-btrfsd` las agrega al menú de GRUB.

## Disco (btrfs)

Subvolúmenes `@`, `@home`, `@cache`, `@log` y `@swap`, con `compress=zstd:1` y
`noatime`. Es el esquema que esperan snapper y grub-btrfs. Swap: zram (de
`nandios-defaults`); el archivo de swap se ofrece solo para hibernar.

## Arranque del sistema instalado

- `initcpiocfg`: initramfs basado en systemd; agrega `kms` y `plymouth` solos,
  porque el tema está instalado.
- `grubcfg`: `quiet splash`, `GRUB_THEME` de NandiOS, `os-prober` activo
  (Windows en el menú), recuerda la última opción elegida.
- `bootloader`: GRUB en BIOS y UEFI (id `NandiOS`, más la ruta de respaldo
  `EFI/BOOT/BOOTX64.EFI`).

## En la ISO

- Acceso **"Instalar NandiOS"** en el escritorio live.
- El usuario `live` no tiene contraseña. Una regla de polkit, solo de la ISO,
  le permite abrir el instalador sin que se la pida.
- Checklist de prueba: `nandios-iso/docs/02-compilar-y-probar.md`.
