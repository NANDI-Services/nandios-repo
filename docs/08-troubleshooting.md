# 8 · Solución de problemas

Casos reales que aparecieron al montar el pipeline, más los previsibles.

## CI

### `gpg: no valid OpenPGP data found` → `Could not import GPG key`

El Secret `GPG_PRIVATE_KEY` está vacío o se corrompió al cargarlo. Pasó al
cargarlo con un pipe de PowerShell 5.1. Recargalo desde bash:

```bash
gh secret set GPG_PRIVATE_KEY -R Rettercorp/nandios-repo < nandios-signing-PRIVATE.asc
```

### `Failed to lsf ... ListObjectsV2 ... StatusCode: 403`

Credenciales de R2 inválidas: token borrado, permisos equivocados, otro
bucket, o un `\r`/salto de línea dentro del Secret (también pasó por el pipe
de PowerShell). Recrear el token y cargar los Secrets con `--body`
([GitHub](03-github.md#️-cargar-secrets-sin-romperlos)).

El script **aborta a propósito** en este punto: seguir sin el estado remoto
reconstruiría una DB vacía y despublicaría todo.

### `==> ERROR: One or more files did not pass the validity check!`

El `sha256sums` del PKGBUILD no coincide. Causas típicas: el upstream
re-subió el archivo con la misma URL, o un archivo local cambió de fin de línea
(CRLF). `.gitattributes` fuerza LF. Si editás en Windows, verificalo con
`git ls-files --eol`.

### Un paquete no se recompila aunque cambié el PKGBUILD

Es el comportamiento esperado: si `nombre-pkgver-pkgrel` ya está publicado, se
saltea. Subí `pkgrel` ([reglas](05-paquetes.md#reglas-de-oro)).

### `makepkg: error: target not found: <dep>`

La dependencia no está en los repos oficiales (puede ser del AUR o de otro
paquete de `nandios`). Hoy no se resuelve: hay que empaquetarla y agregar el
repo `nandios` al contenedor de build (ver [roadmap](09-roadmap.md)).

### Aviso `Node.js 20 is deprecated`

Se resolvió usando `actions/checkout@v5` y `actions/upload-artifact@v7`.

## Repositorio público

### El dominio no resuelve o apunta a una IP interna

Si `nslookup repo.rettercorp.com` devuelve una IP privada (por ejemplo
`10.x.x.x`), el DNS de tu red (router, Pi-hole, AdGuard, DNS de la oficina)
tiene un override o un comodín para `rettercorp.com`. Comparalo con un DNS
público:

```bash
nslookup repo.rettercorp.com 1.1.1.1
```

Las IPs correctas son de Cloudflare (`104.21.x.x`, `172.67.x.x`, `2606:4700:…`).
Solución: borrar el override en el DNS local o agregar una excepción para
`repo.rettercorp.com`.

### `403` justo después de configurar el dominio

Mientras Cloudflare activa el dominio propio y su certificado, durante unos
minutos puede responder `403`. Esperá y volvé a probar.

### Se ve una DB vieja

La DB se sube con `Cache-Control: no-cache`. Si igual aparece vieja, purgá la
caché en Cloudflare → zona `rettercorp.com` → *Caching* → *Purge* (URL
`https://repo.rettercorp.com/x86_64/nandios.db`).

## Comandos útiles

```bash
gh run list -R Rettercorp/nandios-repo              # últimas corridas
gh run view <id> -R Rettercorp/nandios-repo --log-failed
gh workflow run build.yml -R Rettercorp/nandios-repo
curl -sI https://repo.rettercorp.com/x86_64/nandios.db   # 200 + no-cache
```
