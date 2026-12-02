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
| Google Chrome | `google-chrome` | `.deb` oficial de Google | Privativa | ⚠️ ver [licencias](#licencias) |
| Brave | `brave-bin` | `.zip` oficial (GitHub de Brave) | MPL-2.0 | PKGBUILD mantenido por Brave en el AUR |
| Jan (IA offline) | `jan-bin` | `.deb` oficial (GitHub janhq/jan) | Apache-2.0 | Elegido sobre LM Studio, que es privativo |
| ArtCraft Launcher | `artcraft-launcher-bin` | `.tar.gz` oficial (storytold/craft-launcher) | MIT/Apache-2.0 | Checksum cruzado con el `SHA256SUMS.txt` del proyecto |
| Heroic Games Launcher | `heroic-games-launcher-bin` | `.pacman` oficial | GPL-3.0 | PKGBUILD mantenido por el equipo de Heroic |
| LocalSend | `localsend-bin` | `.deb` oficial | Apache-2.0 | |
| RustDesk | `rustdesk-bin` | `.pkg.tar.zst` oficial | AGPL-3.0 | Trae servicio `rustdesk.service` (ver abajo) |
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
- Usa el primer navegador disponible entre Chrome, Brave y Chromium. Si no hay
  ninguno, la abre en el navegador predeterminado.
- **Cada WebApp tiene su propio perfil** (`~/.local/share/nandios-webapps/<id>/`):
  sesiones, cookies y notificaciones separadas del navegador principal.
- Ícono propio en el menú y en la barra de tareas (`StartupWMClass=WebApp-<id>`).

Agregar una WebApp: una línea en `_apps` de
`packages/nandios-webapps/PKGBUILD`, su ícono en `source`/`sha256sums`, subir
`pkgver` y sumarla al catálogo.

## Cambios respecto de la lista original

| Pedido | Resolución | Motivo |
|---|---|---|
| UniGetUI (tienda) | **Propuesta:** Discover de KDE + Flatpak/Flathub + PackageKit | UniGetUI es una app WinUI solo para Windows: no existe para Linux |
| Spotify (repo propio) | WebApp | La licencia de Spotify no permite redistribuir su cliente. Alternativa nativa: Flatpak `com.spotify.Client` |
| Stremio (repo propio) | Flatpak `com.stremio.Stremio` | Es la vía oficial en Linux. El cliente nativo (`stremio-linux-shell`) está en beta |
| Jan o LM Studio | Jan | Open source; LM Studio es privativo |
| `p7zip` | `7zip` | `p7zip` ya no existe en Arch |

## Licencias

- **Google Chrome:** sus términos de servicio restringen la redistribución.
  Otros repos binarios de la comunidad Arch lo publican igual, pero es una zona
  gris legal. Alternativa sin redistribución: Flatpak `com.google.Chrome`,
  que descarga Chrome directo de Google al instalar.
- **Logos de las WebApps:** son marcas de sus dueños. Se usan solo como
  íconos de acceso directo, igual que en cualquier lanzador.

## Pendiente para la ISO

- Chrome como navegador predeterminado (`mimeapps.list` de sistema).
- Acceso en el escritorio para ArtCraft Launcher.
- Atajo `Win+Shift+S` para Spectacle.
- RustDesk: decidir si `rustdesk.service` queda habilitado de fábrica (permite
  recibir conexiones remotas: por seguridad, se sugiere **no** habilitarlo
  por defecto).
- Habilitar Flathub y `multilib`.

## Actualizaciones de estos paquetes

Navegadores y apps se actualizan seguido, y Chrome y Brave tienen parches de
seguridad casi semanales. Hoy, para actualizar se sube `pkgver` y el checksum
a mano. El próximo paso es automatizarlo con `nvchecker` (ver
[roadmap](09-roadmap.md)).
