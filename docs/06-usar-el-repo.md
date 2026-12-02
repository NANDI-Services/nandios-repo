# 6 · Usar el repositorio

## En una PC con Arch o NandiOS

### 1. Confiar en la clave de firma

```bash
curl -fsSLO https://repo.rettercorp.com/nandios.asc
sudo pacman-key --add nandios.asc
sudo pacman-key --lsign-key B62712DF251946895F7A5617504E424481698866
```

Comprobá que la huella que imprime coincida **exactamente** con
`B627 12DF 2519 4689 5F7A  5617 504E 4244 8169 8866`.

> En NandiOS esto no hace falta: la ISO trae preinstalado `nandios-keyring`,
> que carga y mantiene la clave solo. El paso manual es para una PC con Arch
> común que quiera usar el repo.

### 2. Agregar el repo a `/etc/pacman.conf`

Al final del archivo, **después** de `[core]` y `[extra]`:

```ini
[nandios]
SigLevel = Required
Server = https://repo.rettercorp.com/$arch
```

- `SigLevel = Required`: pacman rechaza paquetes **y** DB sin firma válida.
- Debajo de `[extra]`: si un paquete existe en ambos repos, gana el oficial.
  Si en algún momento NandiOS necesita pisar un paquete oficial, se mueve
  `[nandios]` arriba de `[core]`, a conciencia.

### 3. Verificar

```bash
sudo pacman -Sy                # tiene que mostrar: nandios downloading...
pacman -Sl nandios             # lista los paquetes del repo
pacman -Si nandios-hello       # detalle; "Validated By: Signature"
sudo pacman -S nandios-hello
nandios-hello                  # imprime el toro
```

Resultado esperado de `pacman -Sl nandios`:

```
nandios nandios-hello 0.1.0-2
nandios nandios-keyring 20261202-1
```

Para desinstalar el paquete de prueba: `sudo pacman -Rns nandios-hello`.

### 4. Dejar la confianza en manos del keyring

```bash
sudo pacman -S nandios-keyring
```

Instala la clave en `/usr/share/pacman/keyrings/` y ejecuta
`pacman-key --populate nandios`. A partir de ahí, si la clave rota o se suma
una, llega como una actualización más (`pacman -Syu`).

## Probar sin una PC con Arch (Docker)

```bash
docker run --rm -it archlinux:latest bash -c '
  pacman-key --init &&
  curl -fsSL https://repo.rettercorp.com/nandios.asc -o /k.asc &&
  pacman-key --add /k.asc &&
  pacman-key --lsign-key B62712DF251946895F7A5617504E424481698866 &&
  printf "\n[nandios]\nSigLevel = Required\nServer = https://repo.rettercorp.com/\$arch\n" >> /etc/pacman.conf &&
  pacman -Sy --noconfirm nandios-hello && nandios-hello'
```

Esto es lo mismo que hace el job `verify` en cada publicación.

## Errores habituales del lado del cliente

| Mensaje | Causa | Solución |
|---|---|---|
| `signature from "NandiOS Repository Signing Key" is unknown trust` | Falta `--lsign-key` | Paso 1 completo |
| `failed retrieving file 'nandios.db' ... 404` | `Server` mal escrito (falta `/$arch`) | Revisar el paso 2 |
| `could not resolve host` / timeout | DNS local con un override de `repo.rettercorp.com` | Ver [troubleshooting](08-troubleshooting.md#el-dominio-no-resuelve-o-apunta-a-una-ip-interna) |
| `invalid or corrupted package (checksum)` | Caché vieja tras republicar la misma versión | No debería pasar si se respeta la [regla 2](05-paquetes.md#reglas-de-oro) |
