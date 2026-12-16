# 11 · Actualizaciones automáticas

Las apps de terceros del repo propio (Brave, Jan, Heroic, LocalSend, RustDesk,
ArtCraft Launcher, UniGetUI) se actualizan solas. Chrome y Stremio vienen de
Flathub y se actualizan por Flatpak. Ninguna versión nueva requiere
intervención manual.

```
cada día 06:17 UTC ─▶ update.yml (nvchecker) ─▶ ¿versión nueva?
                                                  │ sí
                                                  ▼
                        PKGBUILD: pkgver nuevo, pkgrel=1, checksums (updpkgsums)
                                                  │ commit a main
                                                  ▼
                        build.yml ─▶ compila, firma, publica en R2 ─▶ verify
                                                  │
                                                  ▼
                        PCs NandiOS: pacman -Syu recibe la versión nueva
```

## Archivos

| Archivo | Qué hace |
|---|---|
| `updates/nvchecker.toml` | De dónde sale la última versión de cada paquete |
| `scripts/update-packages.sh` | Compara, sube `pkgver`, recalcula checksums, commitea |
| `.github/workflows/update.yml` | Lo ejecuta todos los días y dispara el build |

## Costos

**Cero.** El repositorio es público y GitHub Actions no cobra minutos en
repositorios públicos. Una revisión sin novedades tarda ~1 minuto y no toca
R2. Cuando hay versión nueva, R2 reemplaza la vieja (prune), así que el
almacenamiento se mantiene estable (~1,5 GB de los 10 GB gratis).

## Frecuencia

Diaria, porque los navegadores reciben parches de seguridad casi todas las
semanas. Para cambiarla, en `.github/workflows/update.yml`:

```yaml
- cron: "17 6 * * *"        # diario
- cron: "17 6 */10 * *"     # cada 10 días
```

> GitHub pausa los workflows programados de un repo público tras 60 días sin
> actividad. Los commits del propio actualizador cuentan como actividad. Si
> igual se pausa, se reactiva desde la pestaña *Actions*.

## Seguridad

- Solo se aceptan versiones con formato válido (`^[0-9][0-9A-Za-z._+]*$`):
  un texto raro del upstream nunca llega al PKGBUILD.
- Las fuentes se descargan de las URLs oficiales ya fijadas en cada PKGBUILD.
  `updpkgsums` registra el checksum y el build lo vuelve a verificar.
- Si una fuente falla (por ejemplo, el upstream todavía no subió el archivo),
  ese paquete se saltea y se reintenta al día siguiente. Los demás siguen.
- Un build que falla no publica nada roto: el paquete anterior sigue en el
  repo y el workflow queda en rojo.

## Ejecutar a mano

```bash
gh workflow run update.yml -R NANDI-Services/nandios-repo                 # actualizar ya
gh workflow run update.yml -R NANDI-Services/nandios-repo -f dry_run=true # solo ver qué cambiaría
```

## Agregar un paquete al actualizador

Una entrada en `updates/nvchecker.toml` con el **mismo nombre que la carpeta**
de `packages/`. Fuentes habituales:

```toml
[mi-app-bin]
source = "github"
github = "dueño/repo"
use_latest_release = true
prefix = "v"            # si los tags son v1.2.3
```

Otras fuentes de nvchecker: `regex` (una página o API), `pypi`, `npm`, `aur`,
etc. Ver la [documentación de nvchecker](https://nvchecker.readthedocs.io/).

Los paquetes propios (`nandios-*`) no están en el actualizador: se versionan a
mano.

## Las versiones de terceros se aprueban a mano (desde 2026-12-15)

El bot ya no publica solo: deja los cambios en la rama `bot/updates` y abre un
pull request ("Actualizaciones de terceros"). Al aceptarlo se publican.

Para que pueda abrir el PR: GitHub → organización y repo → Settings → Actions →
General → *Allow GitHub Actions to create and approve pull requests*. Sin eso
abre un issue con el link para crearlo.

Antes de aceptar `rustdesk-bin`, actualizar también el commit de `hbb_common`
en `_sourcecode_extra`.
