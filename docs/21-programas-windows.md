# 21 · Programas de Windows (`.exe` / `.msi`)

Quien viene de Windows baja `instalador.exe` y lo abre: es un reflejo. En
NandiOS, el doble clic sobre un `.exe` o un `.msi` abre **"Esto es un programa
de Windows"** (`nandios-exe`, en `nandios-tools`) en lugar de no hacer nada o
mostrar un error de Wine.

## Qué muestra

1. **El nombre real del programa:** lee el `ProductName` (o `FileDescription`)
   del recurso de versión del `.exe` (lo que Windows muestra en
   *Propiedades*). Si no está, limpia el nombre del archivo ("setup", "x64",
   versiones…).
2. **La versión para NandiOS**, de una tabla de unos 40 programas comunes:
   - ya está en NandiOS → *Abrir* (Chrome, VLC, WhatsApp, RustDesk, PdfCraft…);
   - está en Flathub o en los repos → *Instalar* con un clic (Spotify, Zoom,
     Discord, OBS, Firefox, Minecraft con Prism Launcher…);
   - no funciona en Linux → la alternativa (Office → WordCraft/GridCraft/
     DeckCraft u office.com; Photoshop → GIMP/Krita/PhotoCraft; Premiere →
     Kdenlive);
   - no hace falta → explicación (antivirus, "optimizadores", drivers, WinRAR).
3. **Si no la conoce:** busca en Flathub por el nombre (`flatpak search`) y
   ofrece *Instalar* en los primeros resultados.
4. **Probar abrirlo igual** con Wine (`.msi` con `msiexec /i`). Si Wine no
   está, ofrece instalarlo (unos 500 MB, una sola vez) y recomienda Steam,
   Heroic o Lutris para juegos.

La tabla está en `packages/nandios-tools/nandios-exe.py` (`KNOWN`). Las claves
largas coinciden en cualquier parte del nombre; las cortas (5 letras o menos),
solo al principio de una palabra. Las entradas más específicas van primero
(Obsidian antes que OBS).

## Asociación

`nandios-exe.desktop` declara los tipos MIME de ejecutables de Windows y
`nandios-defaults` lo pone como predeterminado en `/etc/xdg/mimeapps.list`, así
gana aunque después se instale Wine (que registra su propio cargador). El
usuario puede cambiarlo con *Abrir con… / Recordar*.
