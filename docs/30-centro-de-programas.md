# 30 · Centro de Programas (`nandios-tools` 1.8.0)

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

## Dónde está

Menú de aplicaciones: **Centro de Programas** (palabras clave: tienda, store,
play, apps, instalar, descargar, gratis…), así que se encuentra buscando
«tienda». **Todavía no reemplaza a Discover**: la «Tienda de apps» sigue
anclada donde estaba hasta que se pruebe. Cuando se decida, el cambio es en
`nandios-tienda.desktop` (`Exec` y `Name`), que es a lo que apuntan el
escritorio, la barra, el menú de inicio y la bienvenida.

## Pendiente (V2 y V3)

- **Programas de Arch y de `[nandios]`** (con AppStream de Arch y un ayudante de
  polkit: solo `pacman -S --needed`, nunca `-Sy`), una sola tarjeta por programa
  aunque esté en dos fuentes.
- Actualizaciones de los programas dentro de NandiOS Update.
- Que el ayudante de `.exe` abra directo la ficha del programa equivalente.
- "Instalado" no detecta lo instalado con pacman, solo lo de Flatpak.
