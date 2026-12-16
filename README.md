# NandiOS

**Un sistema operativo gratis, pensado para quien viene de Windows.**
Basado en Arch Linux, totalmente gráfico: se instala, se actualiza y se
arregla sin abrir nunca una consola. Hecho en Argentina por
[NANDI](https://nandi.com.ar).

> **Beta pública.** NandiOS ya se usa en PCs reales, pero todavía estamos
> puliendo detalles. Si algo falla, contanos: es justo lo que necesitamos.

![Bienvenida de NandiOS](docs/img/nandios-bienvenida.png)

## Para quién es

### 🏠 Usuarios domésticos

Para la PC de casa: navegar, WhatsApp, videollamadas, oficina, fotos, música y
películas, imprimir, ver el celular en la PC. Ideal si:

- tu PC no soporta Windows 11 o anda lenta con Windows;
- querés algo **gratis, sin publicidad ni licencias**, que se actualice solo;
- sos la "persona de sistemas" de la familia y querés que les ande sin
  llamarte: no hay consola, y si una actualización sale mal se vuelve atrás
  con un clic.

### 🎮 Gamers

Tildás **"Voy a jugar en esta PC"** al instalar (o tocás *Modo juegos*
después) y queda listo, sin comandos:

- **Steam** con Proton, **Heroic** (Epic, GOG, Amazon) y **Lutris**;
- **driver de NVIDIA** automático (GTX 16xx, RTX y más nuevas), AMD e Intel
  listos de fábrica;
- **GameMode**, **MangoHud** (FPS en pantalla), **Gamescope**, Wine y ajustes
  de SteamOS/CachyOS para que los juegos de Windows anden mejor;
- joysticks de PlayStation, Xbox y Steam reconocidos al enchufarlos.

**Lo que tenés que saber antes:** los juegos online con **anti-trampas a
nivel kernel** no funcionan en Linux. Por ejemplo, Valorant, League of
Legends, Fortnite y Call of Duty. Antes de instalar, buscá los tuyos en
[areweanticheatyet.com](https://areweanticheatyet.com) o en
[ProtonDB](https://www.protondb.com). Si dependés de alguno, conservá Windows
en *dual boot* (NandiOS lo detecta y te deja elegir al prender). Las NVIDIA
GTX 10xx y anteriores funcionan con el driver libre, con menos rendimiento
para juegos.

> **Por ahora no apunta a** servidores ni a empresas con requisitos de
> gestión centralizada: NandiOS está pensada para la PC personal.

## Qué trae

- **Instalador guiado**, con o sin internet: elegís navegador, oficina, apps
  de comunicación y juegos con fotos y explicaciones, como en un celular.
- **Bienvenida** que te deja la PC lista: Wi-Fi, tamaño de pantalla, modo
  claro u oscuro, fondos, y las apps que elegiste instalándose con su barra
  de progreso.
- **NandiOS Update**: actualizaciones automáticas y, si algo sale mal, volver
  atrás con un clic (copias del sistema con btrfs + snapper).
- **Tienda de apps** (Flathub), **Mi celular** (Android y iPhone), **copias de
  seguridad** a un disco externo, **Modo juegos** (Steam, drivers), ayuda
  cuando abrís un `.exe` de Windows y **"Mi PC anda mal"** para diagnosticar.
- **Seguridad de NANDI**: firewall, antivirus y navegación protegida de fábrica.
- En español (Argentina). Soporte técnico de NANDI (arancelado y opcional) por
  WhatsApp desde la misma PC.

## Descargar

| | |
|---|---|
| **ISO (siempre la última)** | **https://repo.rettercorp.com/iso/nandios-latest-x86_64.iso** (~3,6 GB) |
| Verificación SHA256 | https://repo.rettercorp.com/iso/nandios-latest-x86_64.iso.sha256 |
| Requisitos | PC de 64 bits, 2 GB de RAM (4 GB recomendado), 25 GB de disco, pendrive de 8 GB |

## Instalar

1. **Hacé una copia de tus archivos.** Es una beta y el instalador puede
   borrar el disco si así lo elegís.
2. **Grabá la ISO en un pendrive** con [Rufus](https://rufus.ie) (en Windows;
   si pregunta, elegí *modo imagen DD*) o con
   [balenaEtcher](https://etcher.balena.io).
3. **Desactivá Secure Boot.** Casi todas las PCs con Windows 11 lo traen
   activado y, por ahora, NandiOS no arranca con él (firmar el arranque está
   en la hoja de ruta):
   - Si vas a **conservar Windows y tiene BitLocker** (cifrado de disco),
     **anotá antes la clave de recuperación**
     ([aka.ms/myrecoverykey](https://aka.ms/myrecoverykey)): al cambiar
     Secure Boot, Windows te la va a pedir una vez.
   - Reiniciá y entrá a la configuración de la PC (BIOS/UEFI) con la tecla
     que aparece al prender: suele ser **F2**, **Supr**, **F10**, **F1** o
     **Esc**. Desde Windows también: *Configuración → Sistema → Recuperación
     → Inicio avanzado → Solucionar problemas → Configuración de firmware
     UEFI*.
   - Buscá **Secure Boot** (en *Security*, *Boot* o *Authentication*) y ponelo
     en **Disabled**. Guardá con **F10**.
4. **Arrancá desde el pendrive** (menú de arranque: suele ser **F12**, **F11**,
   **F8** o **Esc**). Se abre NandiOS en vivo: probala sin tocar tu disco y,
   si te gusta, tocá **Instalar NandiOS**.

## Problemas conocidos de la Beta 1

- **Secure Boot** tiene que estar desactivado.
- El **dual boot con Windows** y las PCs con **BIOS antigua** están poco
  probados: hacé una copia de todo antes. En Windows, desactivá el *Inicio
  rápido* antes de instalar.
- Si elegís un teclado distinto del latinoamericano, o **cifrar el disco**,
  usá una contraseña solo con letras y números: la pantalla que la pide al
  prender usa teclado en inglés.
- Con muy poco disco (32 GB) las copias del sistema pueden llenarlo.

[Privacidad, licencias y garantía](PRIVACIDAD.md) · [Cambios](CHANGELOG.md)

## Sumarte al proyecto

El código propio de NandiOS es libre ([MIT](LICENSE)) y se arma a la vista de
todos; los programas que incluye conservan sus licencias.
Probándola y contando qué falla ya ayudás muchísimo.

- **Encontraste un problema o tenés una idea:** abrí un
  [issue](https://github.com/NANDI-Services/nandios-repo/issues/new/choose).
- **Querés programar, traducir, diseñar o documentar:** leé
  [CONTRIBUTING.md](CONTRIBUTING.md).
- **La ISO** (qué trae y cómo se arma) vive en
  [nandios-iso](https://github.com/NANDI-Services/nandios-iso).

---

## Para desarrolladores: el repositorio de paquetes

Este repo es el **repositorio pacman propio** de NandiOS.

Acá viven los `PKGBUILD` de las aplicaciones que no están en los repositorios
oficiales de Arch. GitHub Actions los compila, los **firma** y los publica ya
listos (`.pkg.tar.zst`) en Cloudflare R2. La PC del usuario **nunca compila
nada**: solo descarga e instala, igual que con los paquetes oficiales.

```
packages/<app>/PKGBUILD ──push──▶ GitHub Actions (contenedor Arch Linux)
                                   makepkg ▸ firma GPG ▸ repo-add
                                          │ rclone (S3)
                                          ▼
                                 Cloudflare R2 · bucket "nandios-repo"
                                          │ dominio propio
                                          ▼
                           https://repo.rettercorp.com/x86_64/
                                          │
                                          ▼
                                 pacman en cada PC NandiOS
```

**Estado:** ✅ pipeline funcionando de punta a punta. Cada publicación la
verifica automáticamente un Arch limpio que instala el paquete de prueba
`nandios-hello` desde el repo público.

## Uso rápido

```bash
curl -fsSLO https://repo.rettercorp.com/nandios.asc
sudo pacman-key --add nandios.asc
sudo pacman-key --lsign-key B62712DF251946895F7A5617504E424481698866
```

Agregar al final de `/etc/pacman.conf`:

```ini
[nandios]
SigLevel = Required
Server = https://repo.rettercorp.com/$arch
```

```bash
sudo pacman -Sy && pacman -Sl nandios
sudo pacman -S nandios-keyring   # desde acá la confianza la mantiene el paquete
```

En NandiOS todo esto ya viene hecho: la ISO trae `nandios-keyring` y el repo
configurado.

## Documentación

| Documento | Para qué sirve |
|---|---|
| [Arquitectura](docs/01-arquitectura.md) | Cómo encajan las piezas y por qué se eligió cada una |
| [Infraestructura Cloudflare R2](docs/02-cloudflare-r2.md) | Bucket, dominio, token: qué hay creado y cómo rehacerlo |
| [GitHub y Secrets](docs/03-github.md) | Estructura del repo, Secrets, permisos |
| [Pipeline de CI](docs/04-pipeline-ci.md) | Qué hace el workflow paso a paso |
| [Agregar o actualizar paquetes](docs/05-paquetes.md) | La guía del día a día para mantenedores |
| [Usar el repositorio](docs/06-usar-el-repo.md) | Configuración de pacman y verificación |
| [Seguridad y claves](docs/07-seguridad.md) | Clave GPG, tokens, rotación, backups |
| [Solución de problemas](docs/08-troubleshooting.md) | Errores conocidos y cómo resolverlos |
| [Hoja de ruta](docs/09-roadmap.md) | Próximas etapas de NandiOS |
| [Catálogo de software](docs/10-catalogo.md) | Qué apps trae NandiOS, de dónde sale cada una y por qué |
| [Actualizaciones automáticas](docs/11-actualizaciones.md) | Cómo se mantienen al día las apps, sin costo |
| [Bienvenida](docs/16-bienvenida.md) | App `nandi-welcome`: primeros pasos, guía rápida, soporte técnico NANDI |
| [Mi celular](docs/17-mi-celular.md) | App `nandi-celular`: ver y manejar el Android, pantalla y fotos del iPhone |
| [Menú de inicio](docs/18-menu-inicio.md) | `nandios-menu`: menú estilo Windows 11 con el celular a la derecha |
| [Juegos y drivers](docs/19-juegos.md) | `nandios-gaming` (Modo juegos) y `nandios-drivers` (NVIDIA) |
| [NandiOS Update](docs/20-nandios-update.md) | Actualizaciones automáticas, volver atrás y pausa de flota |
| [Programas de Windows](docs/21-programas-windows.md) | Qué pasa al abrir un `.exe` |
| [Mi PC anda mal](docs/22-mi-pc-anda-mal.md) | Diagnóstico, reparación e informe para soporte |
| [Copias de seguridad](docs/23-copias.md) | Copias diarias a un disco externo, como el Historial de archivos |
| [Identidad visual](docs/14-branding.md) | Fondo, tema global, botón de inicio, acento dorado, GRUB |
| [Instalador](docs/15-instalador.md) | Calamares: pasos, selección de apps, limpieza, disco y arranque |
| [Pantalla de arranque](docs/13-plymouth.md) | Tema Plymouth `nandi-os`: diseño, barra de progreso real, cómo habilitarlo |
| [Ajustes de fábrica](docs/12-ajustes-de-fabrica.md) | Los problemas típicos de Arch en una PC hogareña, resueltos de entrada |

## Estructura

```
.
├── .github/workflows/build.yml   # CI: build + verify
├── .github/workflows/update.yml  # actualizador diario (nvchecker)
├── updates/nvchecker.toml        # fuentes de versión de cada paquete
├── packages/                     # un directorio por paquete
│   ├── nandios-keyring/          # clave de firma del repo (ancla de confianza)
│   ├── nandios-webapps/          # lanzador + una WebApp por servicio
│   ├── unigetui-bin/ rustdesk-bin/ artcraft-launcher-bin/ ...
│   └── nandios-hello/            # paquete de prueba del pipeline
├── catalog/nandios-apps.yaml     # catálogo de software (ISO + instalador)
├── scripts/build-repo.sh         # compila, firma, arma la DB, sube a R2
├── keys/nandios.asc              # clave pública de firma
└── docs/                         # documentación
```
