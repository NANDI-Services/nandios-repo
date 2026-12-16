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
| Confianza | El pacman del contenedor confía en `keys/nandios.asc` (igual que la PC de un usuario) |
| Estado remoto | Publicar: `rclone lsf` del bucket + descarga de la DB y sus `.sig`. PR: descarga de la DB pública por HTTPS |
| Repo `[nandios]` local | Se agrega al `pacman.conf` del contenedor: `Server = file:///build/repo` y, de respaldo, el repo público |
| Orden | `tsort` sobre `depends`/`makedepends`/`checkdepends` entre paquetes propios. Un ciclo corta el build |
| Build | En ese orden, si falta algún archivo de `makepkg --packagelist` en R2 → `makepkg --syncdeps --clean --cleanbuild --sign` |
| DB | Después de **cada** paquete: `repo-add --sign --verify` + `pacman -Sy`, así el siguiente ya puede depender de él. Al final, `repo-remove` de los paquetes cuya carpeta ya no existe |
| Symlinks | `nandios.db` → copia real (R2 no tiene symlinks) |
| Subida | 1º paquetes (caché inmutable), 2º DB (`no-cache`), 3º *prune* de archivos huérfanos, 4º `nandios.asc` |
| Artifact | Los `.pkg.tar.zst` de `/build/repo/` quedan descargables 7 días |

### Garantías

- **Credenciales inválidas → aborta** antes de compilar. La DB publicada no se toca.
- **Un PKGBUILD falla** → los demás se publican, el workflow termina en rojo y
  esa corrida no elimina ningún paquete.
- **Nada cambió** → no se sube nada (corrida de ~30 s).
- **Publicar sin `GPG_PRIVATE_KEY`** → aborta: el repo solo sirve paquetes firmados.
- **`keys/nandios.asc` distinto de `packages/nandios-keyring/nandios-pubkey`** → aborta.

## Job `verify` (contenedor `archlinux:latest`)

Simula una PC recién instalada, siguiendo exactamente los pasos de
[Usar el repositorio](06-usar-el-repo.md):

1. Descarga `nandios.asc` desde el dominio público, la agrega y la firma
   localmente (`pacman-key --lsign-key`).
2. Agrega `[nandios]` con `SigLevel = Required` a `/etc/pacman.conf`.
3. `pacman -Sy`, `pacman -Sl nandios`, `pacman -S nandios-hello` (que arrastra
   `nandios-keyring` como dependencia) y lo ejecuta.
4. **Simula la ISO:** borra el keyring de pacman, lo reconstruye solo con
   `pacman-key --populate` (archlinux + nandios, desde `/usr/share/pacman/keyrings`)
   y vuelve a instalar desde `[nandios]`. Si `nandios-keyring` estuviera mal
   armado, falla acá.

Si cualquiera de esos pasos falla, el repositorio público está roto para los
usuarios y el workflow lo marca en rojo.

## Ejecutar a mano

```bash
gh workflow run build.yml -R NANDI-Services/nandios-repo
gh run watch -R NANDI-Services/nandios-repo
```

## Probar localmente (Linux, WSL o Docker)

```bash
docker run --rm -it -v "$PWD":/w -w /w archlinux:base-devel \
  bash scripts/build-repo.sh          # PUBLISH=0: compila todo, no sube nada
```

Sin `GPG_PRIVATE_KEY`, los paquetes se generan sin firmar (sirve para probar
que el PKGBUILD compila).

## Publicación en cuatro pasos (desde 2026-12-15)

Reemplaza lo anterior sobre un único job `build`.

| Job | Qué hace | Secretos |
|---|---|---|
| `build` (`scripts/build-repo.sh`) | compila lo que falta y baja las fuentes copyleft | ninguno |
| `sign` (`scripts/sign-repo.sh`) | revisa, firma y sube a `staging/` | clave GPG y R2 |
| `verify` | instala desde `staging/` en un Arch limpio | ninguno |
| `promote` (`scripts/promote-repo.sh`) | copia al repo público, solo si `verify` pasó | R2 |

`staging/` queda con el repositorio completo (lo que no cambió se copia dentro
del bucket). `sign` no ejecuta nada de los paquetes. Rechaza nombres ajenos, archivos
setuid, scripts de instalación que no estén en git y archivos de sistema no
previstos en paquetes de terceros (lista en `allowed_system_file`). Fuera de
`main` solo corre `build`.

La política `policy/updates.txt` se publica firmada (`updates.txt.sig`) en
`sign`, aunque `verify` falle.
