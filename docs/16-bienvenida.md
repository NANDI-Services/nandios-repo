# 16 · App de bienvenida (`nandi-welcome`)

Python 3 + PySide6 (Qt 6), en un solo archivo: `packages/nandi-welcome/nandi-welcome.py`.
Se abre sola en el primer inicio de sesión y está en el menú como
**"Bienvenida a NandiOS"**.

## Contenido

| Sección | Qué ofrece |
|---|---|
| Encabezado | Isotipo, saludo y botón **Modo claro / Modo oscuro** |
| **Primeros pasos** | Tienda de apps (UniGetUI) · Impresoras (`kcm_printer_manager`) y Escáner (Skanpage) · Mi celular (`nandi-celular`; si no está, KDE Connect) · Juegos (*Preparar la PC para juegos* o *Abrir Steam*) · Actualizar el sistema (Konsole con `sudo pacman -Syu`; antes, snap-pac guarda una instantánea) |
| **Guía rápida** | Instalar programas sin `.exe` (UniGetUI) · volver atrás con una instantánea desde el menú de arranque ("NandiOS snapshots") · tabla de atajos (Win+Shift+S, Ctrl+Shift+Esc, etc.) |
| **Soporte técnico NANDI** | Aclara que **el sistema es gratuito y la asistencia remota es un servicio arancelado**, no incluido. Botón principal "Solicitar asistencia en nandi.com.ar" y secundario "Abrir RustDesk" (para cuando la sesión ya está coordinada) |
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
