# 28 · Qué distribuye NandiOS y con qué licencia

NandiOS es una distribución **gratuita para el público**. Todo lo que va en la
ISO o en el repo `[nandios]` lo **redistribuye NANDI**, así que cada pieza
tiene que permitirlo. Auditoría del 2026-12-03 y lo que se cambió.

## Regla general

| Caso | Cómo se hace |
|---|---|
| Software libre que se puede redistribuir | En el repo `[nandios]` o en la ISO, **con su licencia** en `/usr/share/licenses/<paquete>/` |
| Copyleft (GPL/AGPL) que redistribuimos en binario | Además, **el código fuente exacto de esa versión** en `https://repo.rettercorp.com/sources/` (variable `_sourcecode=` en el PKGBUILD; `build-repo.sh` lo baja del sitio oficial y lo sube si falta) |
| Licencia personal o sin permiso de redistribución (Chrome, Cloudflare WARP) | **Nunca** en el repo ni en la ISO: la PC lo baja del proveedor (Flathub oficial, o el repo de Cloudflare con aceptación de términos) |
| Programas con versión **oficial en Flathub** | Desde Flathub; NandiOS no los aloja |
| Marcas de terceros (nombres, logos) | Solo para **identificar** el programa, nunca como parte de NandiOS ni en su publicidad |
| Lo que viene de Arch Linux | Cada paquete con su licencia; el código fuente está público en Arch |

## ArtCraft (WordCraft, GridCraft, DeckCraft, PdfCraft, MailCraft, Launcher)

- **Software:** MIT **o** Apache-2.0 (a elección). Se puede redistribuir;
  usamos MIT, que solo exige incluir la licencia (los paquetes `*-bin` la
  instalan). No está en Flathub, así que sigue en `[nandios]`, armado desde
  los `.deb` oficiales **sin modificar**.
- **Marcas:** "ArtCraft" y sus logos **no son libres**
  (`docs/brand/LICENSE-brand.txt` de cada repo). Se permiten **dentro de sus
  propios programas oficiales** (sus íconos, en sus builds oficiales: OK) y
  prohíben que el nombre aparezca "en la publicidad o el marketing de
  cualquier otra cosa" o que sugiera respaldo.
- **Antes:** venían **preinstaladas en la ISO** ("por defecto"), con la
  diapositiva **"Suite ArtCraft"** en el instalador, un grupo "Suite
  ArtCraft" y "PhotoCraft desde ArtCraft Launcher" en el ayudante de `.exe`.
- **Ahora (decidido 2026-12-03):**
  - **No vienen en la ISO.** El instalador tiene un paso **"Oficina"**
    (`packagechooser@oficina`, imágenes propias de NandiOS, sin logos ajenos)
    para elegir **LibreOffice (recomendado)**, **Apps Craft (del proyecto
    ArtCraft)** o **Ninguna por ahora**. Cada opción dice su licencia; las apps
    Craft aclaran que son de un proyecto independiente **no asociado a NANDI**
    y que al elegirlas se aceptan sus términos. Se bajan durante la
    instalación (o en el primer arranque si no hubo internet).
  - El nombre ArtCraft solo aparece en esa opción, para identificarlas. La
    diapositiva pasó a "Tu oficina, a tu elección"; el ayudante de `.exe` y la
    guía de la Bienvenida hablan del "paquete de oficina que elegiste".
  - Los documentos de Office se abren con lo que haya
    (`mimeapps.list`: Craft → LibreOffice; PDF: PdfCraft → Okular).
- Pendiente opcional: escribirle al equipo de ArtCraft (borrador abajo).

## Auditoría del resto

| Programa | En la ISO | Licencia | Cambio |
|---|---|---|---|
| RustDesk (`rustdesk-bin`) | Sí | AGPL-3.0 | Licencia incluida; código fuente de cada versión en `/sources/` |
| Calamares | Sí | GPL-3.0 | Código fuente en `/sources/` |
| UxPlay | No | GPL-3.0 | Ya incluía la licencia; código fuente en `/sources/` |
| LocalSend (`localsend-bin`) | Sí | Apache-2.0 | Licencia incluida |
| UniGetUI | Sí | MIT | OK (incluye la licencia) |
| Brave | No | MPL-2.0 + marca registrada | **Sale del repo**: Flathub oficial `com.brave.Browser` |
| Heroic | No | GPL-3.0 | **Sale del repo**: Flathub `com.heroicgameslauncher.hgl` (el Modo juegos lo instala desde ahí) |
| Jan | No | Apache-2.0 | **Sale del repo**: Flathub `ai.jan.Jan` |
| Google Chrome | No | Privativa | OK: Flatpak oficial, se baja de Google al primer arranque |
| Cloudflare WARP | No | Personal | OK: se baja de Cloudflare al activarla, con aceptación de términos |
| Apps web (ChatGPT, WhatsApp, Spotify…) | WhatsApp sí | MIT (lanzadores) | Usan íconos con los logos de esas empresas (set dashboard-icons, Apache-2.0): uso para identificar el servicio, riesgo bajo |
| Paquetes de Arch (kernel, KDE, firmware…) | Sí | Cada uno la suya | Código fuente público en Arch |

## Borrador de mail para el equipo de ArtCraft

> Asunto: NandiOS ofrece las apps Craft en su instalador
>
> Hola, equipo de ArtCraft:
>
> Somos NANDI (nandi.com.ar), de Argentina. Armamos **NandiOS**, una
> distribución Linux gratuita para el público, pensada para gente que viene de
> Windows.
>
> En el instalador hay un paso "Oficina" donde la persona elige su paquete de
> oficina. Una de las opciones son sus apps (WordCraft, GridCraft, DeckCraft,
> PdfCraft, MailCraft y el lanzador), que instalamos desde nuestro repositorio
> a partir de sus `.deb` oficiales, sin modificar y con su licencia MIT. Las
> nombramos solo para identificarlas y aclaramos que son de un proyecto
> independiente, no asociado a NANDI. No usamos sus logos fuera de sus
> propios programas.
>
> Les escribimos para contarles y para pedir su conformidad por escrito para
> mencionarlas así. Si prefieren otra forma (otro texto, que se instalen desde
> otro lugar, o no figurar), lo ajustamos.
>
> ¡Gracias por el trabajo que hacen!
>
> Equipo NANDI
