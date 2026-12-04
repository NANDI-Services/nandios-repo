# 14 · Identidad visual (`nandios-branding`)

Todo lo visual de NandiOS, salvo la pantalla de arranque (ver
[Plymouth](13-plymouth.md)), viene en un paquete. Por eso un cambio de imagen
llega también a las PCs ya instaladas con una actualización. Son
**valores por defecto del sistema**: si el usuario cambia algo, su elección
manda.

| Pieza | Qué es | Dónde |
|---|---|---|
| Esquemas de color | **Nandi Oscuro** (`NandiDark`, por defecto) y **Nandi Claro** (`NandiLight`) | `/usr/share/color-schemes/` |
| Fuentes | IBM Plex Sans (interfaz) y JetBrains Mono (títulos de ventana, monoespaciada) | `/etc/xdg/kdeglobals` |
| Íconos | `Papirus-Nandi-Dark` / `Papirus-Nandi`: Papirus con carpetas ámbar (`paleorange`) | `/usr/share/icons/` |
| Translucidez | Blur de KWin activado (panel y menú de inicio) | `/etc/xdg/kwinrc` |
| Fondo | `fondo.jpg` (2752×1536): isotipo sobre grilla Deep Navy | `/usr/share/wallpapers/NandiOS` |
| Tema global "NandiOS" | Breeze + fondo + botón de inicio + acento dorado | `/usr/share/plasma/look-and-feel/org.nandios.desktop` |
| Predeterminado del sistema | `LookAndFeelPackage=org.nandios.desktop`, `AccentColor=193,142,58` | `/etc/xdg/kdeglobals` |
| Botón de inicio | Isotipo de NANDI (ícono `nandios-logo`) | Script de panel del tema global |
| Ícono `nandios-logo` | Isotipo, de 16 a 256 px | `/usr/share/icons/hicolor/*/apps/` |
| Logo del sistema | "Acerca de este sistema" muestra el toro | `LOGO=nandios-logo` en `os-release` (`nandios-release`) |
| Bloqueo de pantalla | Mismo fondo | `/etc/xdg/kscreenlockerrc` |
| Sin pantalla de carga de Plasma | La de KDE usa un spinner (prohibido por el manual): de Plymouth se pasa directo al escritorio | `/etc/xdg/ksplashrc` |
| Inicio de sesión (SDDM) | Tema Breeze con el fondo de NandiOS | `/usr/share/sddm/themes/breeze/theme.conf.user` |
| Menú de arranque (GRUB) | Tema "nandios" | `/usr/share/grub/themes/nandios` |

## Colores

Generados por `packages/nandios-branding/tools/make-colorschemes.py`, que
también escribe el `kdeglobals` de sistema. KDE no aplica un esquema solo por
su nombre: las apps leen las secciones `[Colors:*]`, por eso `kdeglobals` las
lleva completas.

| Rol | Nandi Oscuro | Nandi Claro |
|---|---|---|
| Ventana | Deep Navy `#152331` | `#EEF1F4` (nunca blanco puro) |
| Vistas / listas | Navy Lifted `#1A2B3C` | `#F7F8FA` |
| Botones / alternado | Navy Medium `#1E3347` | `#E4E8ED` |
| Texto | White Primary `#FFFFFF` | Deep Navy `#152331` |
| Texto secundario | Muted Steel `#A0AEC0` | Slate Dim `#64748B` |
| Acento / selección | Warm Gold `#C18E3A` con texto Deep Navy (~5,5:1) | ídem |
| Enlaces | Gold Glow `#D4AF6A` | Deep Gold `#9E732E` |

Estados (solo para estados): Success `#22C55E`, Warning `#F59E0B`, Error
`#EF4444`. Ningún contenedor usa negro puro.

Cambiar de modo: app de bienvenida, o *Preferencias del sistema → Colores*.

## Íconos: carpetas ámbar sin tocar Papirus

`papirus-folders` reescribe archivos de `papirus-icon-theme`, que son de
pacman, y eso choca con cada actualización. En cambio, el `build()` del
paquete crea dos temas propios (`Papirus-Nandi`, `Papirus-Nandi-Dark`) que
heredan de Papirus y solo agregan enlaces: cada ícono de carpeta que en Papirus
apunta a la variante azul por defecto apunta, en el nuestro, a la variante
`paleorange`. Para usar pizarra oscuro en vez de ámbar, cambiar
`_folder_color=bluegrey` (o `nordic`) en el PKGBUILD y subir `pkgver`.

## Cómo se aplica

- **Fondo y botón de inicio:** Plasma arma el escritorio de cada usuario
  nuevo con el script de panel (`contents/layouts/org.kde.plasma.desktop-layout.js`)
  del tema global predeterminado. El de NandiOS carga el panel estándar de
  Breeze y después le pone el isotipo al lanzador (Kickoff, Kicker o
  Kickerdash) y el fondo de NandiOS a los escritorios.
- **Barra de tareas, como Windows:** el mismo script ancla Archivos, Chrome,
  Tienda de apps (UniGetUI), MailCraft, WordCraft, GridCraft y PdfCraft.
- **Menú inicio:** favoritos Chrome, Dolphin, **Mi celular**, Tienda, MailCraft,
  WordCraft, GridCraft, DeckCraft, PdfCraft, Bienvenida y Preferencias. Kickoff
  los importa en su primer inicio (`favorites` + `favoritesPortedToKAstats=false`);
  después viven en KActivities y el script ya no los toca.
- **Solo apps instaladas:** las dos listas pasan por `applicationExists()`. Un
  lanzador de una app que no está aparece como un **ícono de archivo en blanco**
  (se vio en la prueba), y el usuario pudo destildar apps en el instalador.
- **Menú de inicio NandiOS** (estilo Windows 11, con el celular a la derecha):
  el layout arma el panel con él; a los usuarios anteriores se lo cambia
  `nandios-desktop-setup` una vez (ver [Menú de inicio](18-menu-inicio.md)).
- **Íconos del escritorio** (`nandios-desktop-setup`, autostart en cada inicio
  de sesión): Carpeta personal, Papelera, Mi celular, WordCraft, GridCraft,
  DeckCraft, PdfCraft, MailCraft, Tienda de apps (UniGetUI renombrado) y Chrome,
  en columna a la izquierda (`arrangement=1`). Cada uno se pone **una sola
  vez** (`~/.local/state/nandios/desktop-setup`): si el usuario lo borra, no
  vuelve. Se copian con permiso de ejecución, que Plasma exige para abrirlos
  sin preguntar.
- **Chrome llega tarde:** lo instala Flatpak en el primer arranque y muchas
  veces termina después del primer inicio de sesión. El script lo espera hasta
  30 minutos y entonces pone su ícono y lo ancla en la barra después de Archivos
  (`qdbus6 … evaluateScript`). Si no llegó a tiempo, no entra en los favoritos
  del menú (están en KActivities y solo se siembran para usuarios nuevos).
- **Usuarios que ya existían:** conservan su escritorio. Para aplicarlo:
  *Preferencias del sistema → Tema global → NandiOS*. Si el usuario eligió
  otro tema global (por ejemplo Breeze Oscuro), Plasma usa el panel de ese
  tema y no el de NandiOS.
- **Acento dorado:** el manual de marca define el dorado como único color de
  acento. Botones, selección y foco lo usan.

## GRUB

```
background.png   1920×1080: Deep Navy, grilla sutil (opacidad 0.05), marca apilada
theme.txt        menú en JetBrains Mono, opción elegida con barra dorada,
                 cuenta regresiva = barra horizontal dorada (como la pantalla de carga)
*.pf2            JetBrains Mono generada al compilar (grub-mkfont)
```

- El instalador lo activa con `GRUB_THEME` en `/etc/default/grub`
  (`nandios-calamares`, `grubcfg.conf`).
- El `build()` del paquete genera las tipografías y **falla** si `theme.txt`
  nombra una que no existe. GRUB las busca por nombre exacto y, si no la
  encuentra, usa una de reemplazo.
- Probar sin reiniciar: `grub2-theme-preview` (AUR) o una VM.
- La ISO live arranca con systemd-boot (UEFI) y syslinux (BIOS), así que el
  tema de GRUB se ve en el sistema **instalado**.

## Regenerar las imágenes

Íconos, fondo de GRUB y resaltado del menú salen de las capas del tema de
Plymouth (`packages/plymouth-theme-nandi-os/*.png`), que a su vez salen del
manual de marca. Después de regenerar: actualizar los checksums
(`updpkgsums`) y subir `pkgver`.

## Fondos NANDI (`nandios-branding` 1.5.0)

Además del fondo original (`/usr/share/wallpapers/NandiOS`), hay 7 fondos
dibujados con la paleta de la marca: Deep Navy, Navy Lifted, Warm Gold y
Steel. Los genera `scripts/make-wallpapers.py` (Pillow + numpy) en
3840×2160, con semillas fijas, así que regenerarlos da lo mismo.

| Id | Nombre | Idea |
|---|---|---|
| Ondas | Ondas doradas | curvas de nivel doradas sobre navy |
| Circuito | Circuito | pistas de circuito con nodos (ciberseguridad); el lado izquierdo queda libre para los íconos |
| Amanecer | Amanecer | sol dorado en el horizonte, grilla en perspectiva |
| Hexagonos | Hexágonos | panal que aparece desde una esquina, algunas celdas en dorado |
| Constelacion | Constelación | estrellas unidas por líneas doradas (una red como cielo) |
| Medianoche | Medianoche | navy liso con un brillo dorado en la esquina; el más tranquilo |
| Claro | Claro | papel cálido con líneas finas, para el modo claro |

- Salida: `packages/nandios-branding/wallpapers/<Id>.jpg`, más
  `<Id>-thumb.jpg` (480×270) y `names.txt` (`Id|Nombre`).
- El PKGBUILD instala cada uno como paquete de Plasma en
  `/usr/share/wallpapers/NandiOS-<Id>/` (`contents/images/3840x2160.jpg`,
  `contents/screenshot.jpg` y `metadata.json`), con el nombre "NANDI
  <Nombre>". Aparecen en la Bienvenida y en el selector de fondos de Plasma.
- `nandios-branding` depende de `archlinux-wallpaper` (36 MB, CC0/SPL),
  para ofrecer también fondos de Arch Linux.

Regenerar:

```
python scripts/make-wallpapers.py
```

Después: subir `pkgver` de `nandios-branding`.
