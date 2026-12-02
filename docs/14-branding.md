# 14 · Identidad visual (`nandios-branding`)

Todo lo visual de NandiOS, salvo la pantalla de arranque (ver
[Plymouth](13-plymouth.md)), viene en un paquete. Por eso un cambio de imagen
llega también a las PCs ya instaladas con una actualización. Son
**valores por defecto del sistema**: si el usuario cambia algo, su elección
manda.

| Pieza | Qué es | Dónde |
|---|---|---|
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

## Cómo se aplica

- **Fondo y botón de inicio:** Plasma arma el escritorio de cada usuario
  nuevo con el script de panel (`contents/layouts/org.kde.plasma.desktop-layout.js`)
  del tema global predeterminado. El de NandiOS carga el panel estándar de
  Breeze y después le pone el isotipo al lanzador (Kickoff, Kicker o
  Kickerdash) y el fondo de NandiOS a los escritorios.
- **Usuarios que ya existían:** conservan su escritorio. Para aplicarlo:
  *Preferencias del sistema → Tema global → NandiOS*.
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
