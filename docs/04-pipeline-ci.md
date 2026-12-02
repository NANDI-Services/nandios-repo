# 4 · Pipeline de CI

Archivos: [`.github/workflows/build.yml`](../.github/workflows/build.yml) y
[`scripts/build-repo.sh`](../scripts/build-repo.sh).

## Disparadores

| Evento | Publica | Notas |
|---|---|---|
| `push` a `main` (rutas `packages/`, `scripts/`, `keys/`, workflow) | ✅ | Caso normal |
| `workflow_dispatch` (botón *Run workflow*) | ✅ | Reintentos, primer deploy |
| `pull_request` | ❌ | Solo compila y guarda los paquetes como artifact |

`concurrency: publish` encola las publicaciones: nunca corren dos a la vez.

## Job `build` (contenedor `archlinux:base-devel`)

| Paso | Qué hace |
|---|---|
| Preparación | `pacman -Syu`, instala `git rclone sudo`, crea el usuario `builder` (makepkg no corre como root) |
| `makepkg.conf.d/nandios.conf` | `PKGDEST`, `PACKAGER`, `MAKEFLAGS=-j$(nproc)`, `OPTIONS` sin paquetes `-debug` |
| Clave GPG | Importa `GPG_PRIVATE_KEY` en el usuario `builder` y define `GPGKEY` |
| Estado remoto | `rclone lsf` del bucket y descarga de `nandios.db.tar.gz`, `nandios.files.tar.gz` y sus `.sig` |
| Build | Por cada `packages/*/PKGBUILD`: si falta algún archivo de `makepkg --packagelist` en R2 → `makepkg --syncdeps --clean --cleanbuild --sign` |
| DB | `repo-add --sign --verify` con lo nuevo y `repo-remove` de los paquetes cuya carpeta ya no existe |
| Symlinks | `nandios.db` → copia real (R2 no tiene symlinks) |
| Subida | 1º paquetes (caché inmutable), 2º DB (`no-cache`), 3º *prune* de archivos huérfanos, 4º `nandios.asc` |
| Artifact | `/build/out/` queda descargable 7 días |

### Garantías

- **Credenciales inválidas → aborta** antes de compilar. La DB publicada no se toca.
- **Un PKGBUILD falla** → los demás se publican, el workflow termina en rojo y
  esa corrida no elimina ningún paquete.
- **Nada cambió** → no se sube nada (corrida de ~30 s).

## Job `verify` (contenedor `archlinux:latest`)

Simula una PC recién instalada, siguiendo exactamente los pasos de
[Usar el repositorio](06-usar-el-repo.md):

1. Descarga `nandios.asc` desde el dominio público, la agrega y la firma
   localmente (`pacman-key --lsign-key`).
2. Agrega `[nandios]` con `SigLevel = Required` a `/etc/pacman.conf`.
3. `pacman -Sy`, `pacman -Sl nandios`, `pacman -S nandios-hello` y lo ejecuta.

Si cualquiera de esos pasos falla, el repositorio público está roto para los
usuarios y el workflow lo marca en rojo.

## Ejecutar a mano

```bash
gh workflow run build.yml -R Rettercorp/nandios-repo
gh run watch -R Rettercorp/nandios-repo
```

## Probar localmente (Linux, WSL o Docker)

```bash
docker run --rm -it -v "$PWD":/w -w /w archlinux:base-devel \
  bash scripts/build-repo.sh          # PUBLISH=0: compila todo, no sube nada
```

Sin `GPG_PRIVATE_KEY`, los paquetes se generan sin firmar (sirve para probar
que el PKGBUILD compila).
