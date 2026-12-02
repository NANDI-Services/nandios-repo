# 13 · Pantalla de arranque (Plymouth `nandi-os`)

Paquete: `plymouth-theme-nandi-os` (en `packages/plymouth-theme-nandi-os/`).

![Vista previa 1080p](img/plymouth-nandi-os-preview.png)

## Diseño

| Elemento | Fuente | Color |
|---|---|---|
| Fondo | Liso, sin textura | Deep Navy `#152331` |
| Isotipo | Isotipo **oficial** del manual de marca (2400×2400) | Gold Fade `#C18E3A → #9E732E`, 135° |
| Divisor vertical | Regla dorada, como en el logo de marca | Gold Fade vertical |
| `NANDI` | JetBrains Mono Regular | White Primary `#FFFFFF` |
| `OS` | JetBrains Mono Regular | Muted Steel `#A0AEC0` |
| Barra | Pista Navy Lifted `#1A2B3C` con borde Muted Steel; relleno dorado | — |

Composición: posiciones y tamaños medidos sobre `inicio.jpg` (2752×1536),
escalados según la altura de la pantalla. Siguiendo el manual de marca: sin
glow, sin sombras y sin spinners circulares. El único movimiento es la barra.

> **Isotipo:** `inicio.jpg` usa un toro geométrico simplificado. El manual dice
> que el logo no se altera, así que el tema usa el isotipo oficial (el mismo de
> `fondo.jpg`). Si se prefiere la versión simplificada, alcanza con regenerar
> `isotipo.png` desde ese diseño.
>
> **Divisor:** en `inicio.jpg` es vertical; en la versión apilada del manual es
> horizontal. Se respetó `inicio.jpg`. Para cambiarlo: `divider.png` y su
> posición en el script.

## Capas (assets)

Todas a 1,5× de la referencia de 1536 px, para que se vean nítidas hasta en 4K.
Plymouth las escala al cargar.

| Archivo | Qué es |
|---|---|
| `isotipo.png` | Cabeza de toro, transparente, con degradé dorado |
| `divider.png` | Regla vertical dorada |
| `nandi.png`, `os.png` | Wordmark |
| `bar-track.png` | Pista de la barra |
| `bar-fill-left/mid/right.png` | Relleno en 3 piezas: extremos redondeados y centro estirable, así las puntas no se deforman |
| `password-label/entry/bullet.png` | Pedido de contraseña de disco cifrado |

Regenerar (por ejemplo, si cambia el manual de marca):

```bash
cd packages/plymouth-theme-nandi-os
python tools/make-assets.py --isotipo image5.png --fonts ./fonts --out .
python tools/preview.py . preview.png 1920 1080 0.6   # composición de prueba
```

- `image5.png` es el isotipo de 2400×2400 que viene dentro de
  `NANDI-Manual-de-Marca.docx` (`word/media/`).
- `fonts/` necesita `JetBrainsMono-Regular.ttf`, de
  [JetBrains/JetBrainsMono](https://github.com/JetBrains/JetBrainsMono), licencia OFL.

Después de regenerar: actualizar los checksums (`updpkgsums`) y subir `pkgver`.

## La barra sigue el arranque real

`nandi-os.script` registra `Plymouth.SetBootProgressFunction`. **plymouthd**
calcula ese progreso (0 a 1) comparando el tiempo transcurrido con la duración
del arranque anterior, que guarda en `/var/lib/plymouth/boot-duration`. En el
primer arranque estima; desde el segundo, la barra refleja ese equipo.

- La barra **nunca retrocede**, y se suaviza a unos 50 fps (`SetRefreshFunction`).
- Al terminar (`SetQuitFunction`) se completa.
- **Apagado y reinicio:** se muestra la marca sin barra.
- **Disco cifrado:** la barra se oculta y aparece el campo de contraseña con
  marco dorado y puntos blancos.
- **Mensajes del sistema** (fsck, actualizaciones): en Muted Steel, debajo de la barra.

## Paquete

`PKGBUILD` instala en `/usr/share/plymouth/themes/nandi-os/`.

- **Habilitado por defecto** (`.install`): si el tema activo es uno de los de
  fábrica (`bgrt`, `spinner`, `text`, `details`), pasa a `nandi-os`. Si el
  usuario eligió otro tema, se respeta.
- **Hook de pacman** `91-nandi-os-initramfs.hook`: cuando se instala o
  actualiza el tema, regenera el initramfs (`mkinitcpio -P`). Lo hace solo si
  `nandi-os` es el tema activo y el hook `plymouth` está en mkinitcpio.
- Licencias: código MIT. Isotipo y wordmark son marca de NANDI Services,
  usados con permiso (ver `LICENSE`).

## Habilitarlo en un sistema instalado

1. `sudo pacman -S plymouth-theme-nandi-os` (trae `plymouth`).
2. Agregar el hook `plymouth` a mkinitcpio, después de `systemd` o de `udev` y
   **antes** de `sd-encrypt` o `encrypt`:

   ```bash
   # /etc/mkinitcpio.conf.d/10-plymouth.conf
   HOOKS=(base systemd plymouth autodetect microcode modconf kms keyboard sd-vconsole block sd-encrypt filesystems fsck)
   ```

   (Con un initramfs basado en `udev`: `base udev plymouth autodetect ...`.)
   El hook `kms` hace que el splash aparezca enseguida y a la resolución nativa.
3. Parámetros del kernel: agregar `quiet splash` (GRUB: `GRUB_CMDLINE_LINUX_DEFAULT`
   en `/etc/default/grub` y después `grub-mkconfig -o /boot/grub/grub.cfg`;
   systemd-boot: línea `options` de la entrada).
4. `sudo plymouth-set-default-theme -R nandi-os` (`-R` regenera el initramfs).

## Habilitarlo en la ISO (archiso)

Pendiente para cuando se integre la parte visual. Pasos en `nandios-iso`:

1. **Catálogo:** agregar `plymouth-theme-nandi-os` a `preinstalado`.
2. **`profile/airootfs/etc/mkinitcpio.conf.d/archiso.conf`:** agregar
   `plymouth` y `kms` después de `udev`:

   ```
   HOOKS=(base udev kms plymouth microcode modconf memdisk archiso archiso_loop_mnt ...)
   ```
3. **Menús de arranque:** agregar `quiet splash` a la línea de opciones en
   `efiboot/loader/entries/01-archiso-linux.conf`,
   `syslinux/archiso_sys-linux.cfg` y `grub/*.cfg`. Las entradas con lector de
   pantalla quedan **sin** `splash`, para no tapar la consola de accesibilidad.
4. **`profile/airootfs/etc/plymouth/plymouthd.conf`:**
   `[Daemon]` / `Theme=nandi-os` / `ShowDelay=0`.
5. **Instalador (etapa 3):** Calamares copia la configuración. Además se agrega
   el hook al `mkinitcpio.conf` del sistema instalado y `quiet splash` al
   bootloader.

## Probarlo

Sin reiniciar, en una sesión gráfica (como root):

```bash
plymouthd --debug --tty=/dev/tty2 && plymouth show-splash
sleep 10                                     # la barra avanza con el tiempo estimado
plymouth ask-for-password --prompt=test      # vista del pedido de contraseña
plymouth quit
```

O con `plymouth-preview` si está instalado. Prueba real: reiniciar una VM con
el tema activo. Va en la checklist de la ISO.

## Fondo de pantalla (`fondo.jpg`)

Reservado para la etapa visual (tema de Plasma y SDDM). Ese fondo usa el
isotipo oficial y una grilla de líneas finas: la grilla sutil como textura que
el manual permite.
