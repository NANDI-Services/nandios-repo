# NandiOS · Repositorio de paquetes

Repositorio pacman propio de **NandiOS**, una distribución basada en Arch Linux
pensada para reemplazar a Windows en el escritorio del usuario común.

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
│   ├── unigetui-bin/ brave-bin/ jan-bin/ artcraft-launcher-bin/ ...
│   └── nandios-hello/            # paquete de prueba del pipeline
├── catalog/nandios-apps.yaml     # catálogo de software (ISO + instalador)
├── scripts/build-repo.sh         # compila, firma, arma la DB, sube a R2
├── keys/nandios.asc              # clave pública de firma
└── docs/                         # documentación
```
