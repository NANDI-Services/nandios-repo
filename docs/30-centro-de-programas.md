# 30 · Centro de Programas (`nandios-tools` 1.9.0)

Pedido: una tienda **propia y simple**, no para vender nada: un lugar donde
encontrar programas, con la estética de NandiOS. Por eso **no se llama
"tienda"**: se llama **Centro de Programas**, con el subtítulo *"Programas gratis
para tu PC"* (el "gratis" está en el subtítulo, no en el nombre: algunos
programas, como Spotify, son gratis de instalar pero tienen planes pagos).

## Qué ve la persona

- Un **buscador** grande («fotos», «música», «Zoom»; encuentra «Cámara» si se
  escribe «camara»).
- **Categorías en criollo**: Internet, Música y video, Fotos y diseño, Oficina,
  Juegos, Estudio, Programación, Herramientas.
- **Recomendados por NANDI** arriba (lista en `RECOMMENDED`, solo salen los que
  existen en el catálogo) y debajo **todos** los programas (3.387 en la
  prueba), de a 40 con *Mostrar más*.
- Una tarjeta por programa: ícono, nombre, una línea y **un solo botón**:
  *Instalar* → *Instalando…* → *Abrir* / *Quitar*.
- La ficha (tocar la tarjeta): descripción, de quién es, **captura de pantalla**
  y la etiqueta *«No es software libre»* cuando corresponde (si no, *«Licencia
  libre: GPL…»*).
- **Nadie ve** las palabras Flatpak, pacman ni repositorio.

## De dónde salen los datos (y por qué no hay problema de derechos)

- **V1: solo Flathub.** Los datos (nombre, resumen, ícono, categoría, licencia)
  se leen del **AppStream que Flatpak ya bajó a esta PC**
  (`/var/lib/flatpak/appstream/flathub/x86_64/active/appstream.xml.gz`): no se
  consulta ninguna API en cada búsqueda. El texto sale en español cuando el
  programa lo trae; si no, en el idioma original.
- **Las capturas no se copian ni se re-hospedan:** se cargan desde el servidor
  de Flathub solo al abrir la ficha.
- **El centro no distribuye ningún programa:** Flatpak baja cada uno directo de
  Flathub. Los programas con licencia propietaria (Chrome, Spotify, Steam…) se
  ofrecen igual desde Flathub, que tiene permiso para hacerlo, y se marcan.
- El nombre y el ícono de cada programa se muestran solo para identificarlo.

## Cómo funciona por dentro

`/usr/bin/nandios-programas` (PySide6, estilo de `nandiui.py`).

- **Índice:** se lee con `iterparse` (~1 s) y se guarda en
  `~/.cache/nandios/programas-index-v1.json`, que se reutiliza mientras el
  AppStream no cambie (fecha y tamaño). Solo entran los `desktop-application`.
- **ID verdadero:** sale de `<bundle>app/ID/x86_64/stable</bundle>`. Hay
  programas que listan el `.desktop` como id (`org.kde.kdenlive.desktop`) y
  otros cuyo id termina justo así (`org.telegram.desktop`): no se puede recortar
  a ciegas.
- **Buscar:** sin tildes ni mayúsculas; primero los que *empiezan* con lo
  escrito, después los que lo *contienen*, después palabras clave y resumen.
- **Instalar / quitar:** `flatpak install --system -y --noninteractive flathub ID`
  y `flatpak uninstall --system …`, de a uno por vez (cola). No pide contraseña
  a los administradores (regla de polkit de Flatpak, igual que
  [27-tienda](27-tienda.md)). El botón *Abrir* hace `flatpak run ID`.
- **Primera vez / sin catálogo:** si no hay AppStream, agrega el remoto Flathub
  si falta y lo baja (`flatpak update --appstream`), con el mensaje «Preparando
  el catálogo por primera vez…». *Buscar programas nuevos* lo repite cuando se
  quiera.
- **Errores en criollo:** sin internet, sin espacio, sin permiso, programa que
  ya no existe.

## V2 (`nandios-tools` 1.9.0, `nandios-defaults` 1.6.0)

Pedido: sumar los programas de Arch y de NANDI, reemplazar a Discover y poner
las categorías en una **barra lateral con íconos**.

- **Barra lateral** (a la izquierda): *Inicio*, *Mis programas* (lo instalado,
  de las dos fuentes, para poder quitarlo) y las 8 categorías, cada una con su
  ícono del tema (`applications-internet`, `-multimedia`, `-graphics`, `-office`,
  `-games`, `-education`, `-development`, `-utilities`). Elegir una sección
  limpia el buscador; buscar busca en todo. *Inicio* muestra **Recomendados por
  NANDI**, **Oficina y conexión, de otros autores** y todos los demás.
- **Tres fuentes, una sola lista:**
  1. **Flathub** (como en V1, sin contraseña para administradores).
  2. **Repos de Arch**: catálogo de `archlinux-appstream-data`
     (`/usr/share/swcatalog/xml/*.xml.gz`, ~1.400 programas con escritorio, ya
     traducidos al español en gran parte). Cada uno trae su `<pkgname>`.
  3. **Programas de otros autores que distribuimos** (WordCraft, Gridcraft, Deckcraft, PDFcraft,
     Mailcraft, LocalSend, RustDesk): el repo `[nandios]` no trae AppStream, así
     que son una lista fija en `REPO_APPS`, cada uno con su autor real.
- **Sin repetidos:** si un programa está en Flathub y en Arch (mismo id de
  AppStream o mismo nombre) se muestra **una sola vez**, el de Flathub, salvo
  que ya lo tengas instalado desde Arch (entonces se ve ese, para que nunca diga
  «Instalar» sobre algo instalado, como VLC o Chromium).
- **Instalar/quitar de los repos:** `pkexec /usr/lib/nandios/nandios-programas-helper
  install|remove PAQUETE`. **Pide la contraseña una vez** (polkit
  `org.nandios.programas`, `auth_admin_keep`). El ayudante valida el nombre,
  rechaza `nandios-*`/`nandi-*`, exige que el paquete esté en `core`, `extra`,
  `multilib` o `nandios`, y solo ejecuta `pacman -S --needed --noconfirm` o
  `pacman -Rs --noconfirm`: **nunca `-Sy`** (evita actualizaciones a medias;
  el sistema lo actualiza NandiOS Update). Quitar solo vale para paquetes con
  programa en el menú; si otro paquete lo necesita, pacman se niega y se avisa
  («es parte de NandiOS»).
- **Errores en criollo** (`ERR:lock|update|deps|conflict|notfound|space`):
  *NandiOS se está actualizando*, *actualizá NandiOS primero*, etc.
- **Abrir** (Arch/NANDI): `gtk-launch ID` (o `kioclient exec`); Flathub:
  `flatpak run`.
- **Íconos de Arch:** vienen en **JPEG XL** (`.jxl`); Qt los lee con
  `qt6-imageformats` (ahora dependencia de `nandios-tools`). Si no se puede, se
  usa el ícono del tema y, al final, uno genérico.
- **Caché** `programas-index-v3.json`, con clave = fecha y tamaño de **todos**
  los catálogos.
- **Textos en español para programas de Arch** (`TEXTOS_ES` en
  `nandios-programas.py`): cuando el catálogo de Arch trae solo inglés se
  reemplazan el resumen y la descripción. Hoy: Double Commander
  (`pkg:doublecmd-qt6`), que además está en **Recomendados por NANDI**
  (`nandios-tools` 1.14.3). Al cambiar esos textos hay que subir el número del
  caché, porque su clave solo mira los catálogos.
- **Se abre con pedidos:** `nandios-programas --search TEXTO`, `--open ID`
  o `appstream://ID` (con o sin `.desktop`, o nombre de paquete). Lo usan el
  ayudante de `.exe` («Ver en el Centro») y la bienvenida.
- **Reemplazo de Discover:** `nandios-tienda.desktop` (en `nandios-defaults`) ahora
  se llama **Centro de Programas** y ejecuta `nandios-programas`. Conserva el
  nombre de archivo, así el ícono del escritorio, el anclado de la barra y el
  favorito del menú de inicio se migran solos. La ventana usa el nombre de
  escritorio `nandios-tienda` para no duplicar el ícono en la barra. Se sacó
  el `.desktop` propio de `nandios-tools` (evita dos entradas en el menú).
  `nandios-defaults` ya **no depende de `discover`** (queda `flatpak-kcm`);
  en las PCs que ya lo tienen sigue instalado y se abre buscándolo por nombre.
- **Actualizaciones:** los programas de Arch y de Flathub ya los actualiza
  NandiOS Update (`pacman -Syu` + Flatpak): no hay que hacer nada más.

## Pendiente

- Probar en una PC real: instalar y quitar un programa de Arch, los íconos
  `.jxl`, el ícono único en la barra de tareas.
- Programas de AUR o de otras fuentes: no previsto.
