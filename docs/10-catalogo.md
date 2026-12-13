# 10 · Catálogo de software

La lista de software de NandiOS vive en
[`catalog/nandios-apps.yaml`](../catalog/nandios-apps.yaml). De ese archivo
van a salir la lista de paquetes de la ISO y las opciones del instalador.
El CI controla que todo lo marcado como `origen: nandios` exista en
`packages/`.

## Criterio

| Origen | Qué hacemos |
|---|---|
| **Repo oficial de Arch** (`core`, `extra`, `multilib`) | Nada: se instala tal cual desde Arch. Solo se anota en el catálogo. |
| **Repo propio** (`nandios`) | Se empaqueta acá y el CI lo publica precompilado y firmado. |
| **Flathub** | Cuando Flatpak es la vía oficial del fabricante o la única legal para redistribuirlo. |

## Apps del repo propio

| App | Paquete | Fuente | Licencia | Notas |
|---|---|---|---|---|
| Brave | `brave-bin` | `.zip` oficial (GitHub de Brave) | MPL-2.0 | PKGBUILD mantenido por Brave en el AUR |
| Jan (IA offline) | `jan-bin` | `.deb` oficial (GitHub janhq/jan) | Apache-2.0 | Elegido sobre LM Studio, que es privativo |
| ArtCraft Launcher | `artcraft-launcher-bin` | `.tar.gz` oficial (storytold/craft-launcher) | MIT/Apache-2.0 | Checksum cruzado con el `SHA256SUMS.txt` del proyecto |
| PdfCraft | `pdfcraft-bin` | `.deb` oficial (storytold/pdfcraft) | MIT/Apache-2.0 | Suite ArtCraft; ver abajo |
| MailCraft | `mailcraft-bin` | `.deb` oficial (UCSLabs/mailcraft, app de la comunidad del launcher) | MIT/Apache-2.0 | Suite ArtCraft; ver abajo |
| WordCraft | `wordcraft-bin` | `.deb` oficial (storytold/wordcraft) | MIT/Apache-2.0 | Suite ArtCraft ("Word") |
| GridCraft | `gridcraft-bin` | `.deb` oficial (storytold/gridcraft) | MIT/Apache-2.0 | Suite ArtCraft ("Excel") |
| DeckCraft | `deckcraft-bin` | `.deb` oficial (storytold/deckcraft) | MIT/Apache-2.0 | Suite ArtCraft ("PowerPoint") |
| Heroic Games Launcher | `heroic-games-launcher-bin` | `.pacman` oficial | GPL-3.0 | PKGBUILD mantenido por el equipo de Heroic |
| LocalSend | `localsend-bin` | `.deb` oficial | Apache-2.0 | |
| RustDesk | `rustdesk-bin` | `.pkg.tar.zst` oficial | AGPL-3.0 | Trae servicio `rustdesk.service` (ver abajo) |
| UxPlay | `uxplay` | Código fuente (FDH2/UxPlay), **compilado en CI** | GPL-3.0 | Receptor AirPlay para Mi celular. Solo está en AUR; se compila con `NO_MARCH_NATIVE=ON` (ver [Mi celular](17-mi-celular.md)) |
| UniGetUI | `unigetui-bin` | `.deb` oficial NativeAOT (GitHub Devolutions/UniGetUI) | MIT | Ver [UniGetUI](#unigetui) |
| WebApps | `nandios-webapp-*` | propio | MIT | Ver [WebApps](#webapps) |

Los PKGBUILD de terceros salen del AUR. Se revisaron completos antes de
incorporarlos y se mantienen sus autores como *Contributor*.

## WebApps

Un paquete por servicio, para que el instalador los ofrezca por separado:

| Paquete | Abre |
|---|---|
| `nandios-webapp-chatgpt` | https://chatgpt.com |
| `nandios-webapp-gemini` | https://gemini.google.com |
| `nandios-webapp-claude` | https://claude.ai |
| `nandios-webapp-perplexity` | https://www.perplexity.ai |
| `nandios-webapp-deepseek` | https://chat.deepseek.com |
| `nandios-webapp-opencut` | https://opencut.app |
| `nandios-webapp-whatsapp` | https://web.whatsapp.com |
| `nandios-webapp-spotify` | https://open.spotify.com |

Funcionamiento (`/usr/bin/nandios-webapp ID URL`):

- Abre la URL en modo aplicación (`--app`): ventana propia, sin pestañas ni
  barra de direcciones.
- Usa Google Chrome de Flathub (el predeterminado de NandiOS). Si no está,
  el primero disponible entre Brave de Flathub, Chrome nativo, Brave nativo y
  Chromium. NandiOS siempre instala Chromium (`nandios-defaults` 1.5.1), así
  que en la práctica siempre hay uno.
- Si no hay ningún navegador tipo Chrome, la abre en una ventana de Firefox.
  Si no hay ningún navegador, muestra un aviso ("Falta un navegador") y
  **nunca** usa `xdg-open`: el 2026-12-04, sin Chrome, KDE abrió WhatsApp Web
  en el editor de texto.
- **Cada WebApp tiene su propio perfil**: sesiones, cookies y notificaciones
  separadas del navegador principal. Con Chrome de Flathub el perfil vive en
  `~/.var/app/com.google.Chrome/data/nandios-webapps/<id>/`, porque el sandbox
  de Flatpak no deja a Chrome escribir en otro lugar del home. Con un
  navegador nativo vive en `~/.local/share/nandios-webapps/<id>/`.
- Ícono propio en el menú y en la barra de tareas (`StartupWMClass=WebApp-<id>`).

Agregar una WebApp: una línea en `_apps` de
`packages/nandios-webapps/PKGBUILD`, su ícono en `source`/`sha256sums`, subir
`pkgver` y sumarla al catálogo.

## Autoría: lo ajeno no se presenta como propio

Regla del proyecto. Empaquetar un programa **no lo hace nuestro**.

- «De NANDI» / «de NandiOS» se usa solo para lo que escribimos nosotros
  (`nandios-*`, `nandi-*`).
- Todo programa de terceros (apps Craft de ArtCraft, MailCraft de UCSLabs,
  LocalSend, RustDesk, etc.) muestra **su nombre original, sus autores y su
  licencia**, en la tienda, el instalador, las actualizaciones y la web.
- «Recomendados por NANDI» significa que los recomendamos, nada más.

## Suite ArtCraft

ArtCraft Launcher es el "Creative Cloud" de las Craft Apps. NandiOS trae
en el instalador, tildados por defecto, el launcher y lo básico de oficina:

| App | Equivale a | Abre y guarda |
|---|---|---|
| **WordCraft** | Word | `.docx`, `.doc`, `.odt`, `.rtf` |
| **GridCraft** | Excel | `.xlsx`, `.ods`, `.csv` |
| **DeckCraft** | PowerPoint | `.pptx`, `.ppt` |
| **PdfCraft** | Acrobat | `.pdf` |
| **MailCraft** | Outlook | correo, calendario y contactos (Microsoft 365, Outlook.com, IMAP) |

`nandios-defaults` instala `/etc/xdg/mimeapps.list` para que esos archivos
se abran con la suite al hacer doble clic. Si el usuario destildó una app, su
línea se ignora; si elige otra con "Abrir con… / Recordar", gana la suya.

- Las apps se llaman `<app>-bin` a propósito. El launcher lee `pacman -Q` y
  reconoce `<app>`, `<app>-bin`, `<app>-git` y el bundle id. Una app que vino
  de un repositorio pacman la muestra como **instalada** y **no la
  reemplaza**: deja la actualización al gestor de paquetes. Así no hay copias
  duplicadas, y las versiones nuevas llegan por `[nandios]` con el
  actualizador diario.
- Las demás Craft Apps (PhotoCraft, VectorCraft, FilmCraft, etc.) se instalan desde el
  launcher, como siempre.
- MailCraft es una app de la comunidad (`UCSLabs/mailcraft`) que el propio
  launcher lista. Es el repo que usa su catálogo; hay otros proyectos con el
  mismo nombre que no tienen nada que ver.

## UniGetUI

Tienda de apps de NandiOS: una sola interfaz para **Pacman** (repos de Arch +
`[nandios]`) y **Flatpak/Flathub**, además de pip, npm y otros.

- **Por qué no se compila:** el proyecto publica binarios oficiales para Linux
  compilados con NativeAOT (autocontenidos, sin .NET). Compilarlos nosotros
  daría lo mismo, más lento y con más riesgo. Se reempaqueta el `.deb` oficial,
  verificado contra el `checksums.txt` del release.
- **Cómo se actualiza:** como cualquier paquete de `[nandios]`. El
  actualizador diario detecta la versión nueva, el CI la publica y la PC la
  recibe con `pacman -Syu` o desde el propio UniGetUI, que lista sus propias
  actualizaciones de Pacman.
- **Auto-actualizador interno apagado:** con `/opt/unigetui` en manos de
  pacman, UniGetUI no puede reemplazarse a sí mismo y mostraría un aviso de
  "no me puedo actualizar". El lanzador `/usr/bin/unigetui` activa
  `DisableAutoUpdateWingetUI` en la configuración del usuario
  (`~/.local/share/UniGetUI/Configuration/`) antes de abrirlo.
- **Contraseña gráfica:** usa `pkexec`, por eso `polkit` va de base.
- **Requisitos para la ISO:**
  - `/etc/os-release` con `ID_LIKE=arch`. Sin eso, UniGetUI no ofrece Pacman.
  - Flathub habilitado.
- **AUR:** UniGetUI lo soporta a través de `paru` o `yay`, pero eso compila en
  la PC del usuario. NandiOS no los instala, así que esa sección queda
  inactiva. Lo que haga falta del AUR se empaqueta en `[nandios]`.

## Cambios respecto de la lista original

| Pedido | Resolución | Motivo |
|---|---|---|
| Spotify (repo propio) | WebApp | La licencia de Spotify no permite redistribuir su cliente. Alternativa nativa: Flatpak `com.spotify.Client` |
| Stremio (repo propio) | Flatpak `com.stremio.Stremio` | Es la vía oficial en Linux. El cliente nativo (`stremio-linux-shell`) está en beta |
| Jan o LM Studio | Jan | Open source; LM Studio es privativo |
| NoiseTorch o EasyEffects | EasyEffects | Oficial de Arch, con mantenimiento activo y supresión de ruido RNNoise incluida. NoiseTorch solo está en el AUR y está sin cambios desde enero de 2025 |
| Google Chrome (repo propio) | Flatpak oficial `com.google.Chrome` | Los términos de Chrome restringen redistribuirlo; el Flatpak lo descarga de Google al instalar y se actualiza por Flathub |
| `p7zip` | `7zip` | `p7zip` ya no existe en Arch |

## Preinstalados y periféricos (repos oficiales)

| App | Dónde | Notas |
|---|---|---|
| KolourPaint | preinstalado | Edición rápida de imágenes, estilo Paint |
| Mission Center | preinstalado | Monitor del sistema estilo Administrador de tareas. **Ctrl+Shift+Esc** lo abre (ver [ajustes de fábrica](12-ajustes-de-fabrica.md#8--ctrlshiftesc-administrador-de-tareas)) |
| EasyEffects | preinstalado | Supresión de ruido del micrófono. Viene apagada: el usuario la activa en *Entrada → Reducción de ruido* |
| Spectacle | preinstalado | **Win+Shift+S** ya viene de fábrica en Spectacle (como en Windows) |
| Piper | seleccionable · Periféricos | Usa `ratbagd` (se activa solo por D-Bus) |
| Solaar | seleccionable · Periféricos | Trae sus reglas udev; no requiere configuración |
| OpenRGB | seleccionable · Periféricos | Periféricos USB funcionan de entrada; el RGB de placa madre y RAM necesita el módulo `i2c-dev` |

## Licencias

- **Google Chrome:** sus términos de servicio restringen la redistribución,
  así que NandiOS **no** lo publica en `[nandios]`. Se instala con el Flatpak
  oficial `com.google.Chrome`: el paquete de Flathub descarga Chrome directo
  de Google en la PC del usuario (`extra-data`) y Flathub lo mantiene al día.
- **Logos de las WebApps:** son marcas de sus dueños. Se usan solo como
  íconos de acceso directo, igual que en cualquier lanzador.

## Pendiente para la ISO

- Chrome (Flatpak) como navegador predeterminado: `com.google.Chrome.desktop`
  en el `mimeapps.list` de sistema.
- Los Flatpak (Chrome, Stremio) necesitan internet: se instalan durante la
  instalación o en el primer arranque, no van dentro de la ISO.
- Acceso en el escritorio para ArtCraft Launcher.
- RustDesk: decidir si `rustdesk.service` queda habilitado de fábrica (permite
  recibir conexiones remotas: por seguridad, se sugiere **no** habilitarlo
  por defecto).
- Habilitar Flathub y `multilib`.
- `/etc/os-release` con `ID=nandios` e `ID_LIKE=arch` (lo necesita UniGetUI).

## Actualizaciones de estos paquetes

Automáticas y diarias: ver [Actualizaciones automáticas](11-actualizaciones.md).
