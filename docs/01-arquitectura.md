# 1 · Arquitectura

## Objetivo

NandiOS apunta al usuario que hoy usa Windows y no quiere (ni tiene por qué)
saber qué es compilar. Arch tiene paquetes oficiales excelentes, pero muchas
aplicaciones de escritorio solo existen en el AUR, donde **se compilan en la PC
del usuario**. Eso es lento y frágil: falla si cambia una dependencia, si falta
`base-devel` o si el upstream tiene un mal día.

La solución es un **repositorio binario propio**: compilamos una vez, en un
entorno controlado, y distribuimos el resultado. Para el usuario, un paquete de
NandiOS se instala igual que uno oficial: `pacman -S <app>`.

## Componentes

| Pieza | Rol | Por qué esta |
|---|---|---|
| **GitHub (repo público)** | Fuente de verdad: `PKGBUILD`s, scripts, workflow | Historial auditable, PRs, Actions gratis en repos públicos |
| **GitHub Actions** | Compila en un contenedor `archlinux:base-devel` limpio | Builds reproducibles, sin “funciona en mi máquina” |
| **GPG** | Firma cada paquete y la base de datos | pacman verifica integridad y origen (`SigLevel = Required`) |
| **`repo-add`** | Genera la base de datos de pacman (`nandios.db`) | Herramienta estándar de Arch |
| **rclone** | Sube a R2 por la API S3 | Sync incremental, headers por archivo |
| **Cloudflare R2** | Almacena los archivos | Sin costo de egress: las descargas no se cobran |
| **Dominio propio** | `repo.rettercorp.com` sirve el bucket vía la CDN de Cloudflare | URL estable, HTTPS, caché global |

## Flujo de una publicación

1. Un mantenedor modifica `packages/<app>/PKGBUILD` y hace push a `main`.
2. El job **build** lista qué hay publicado en R2 y descarga solo la base de
   datos actual (no los paquetes).
3. Para cada carpeta de `packages/` calcula el nombre exacto del archivo que
   produciría (`makepkg --packagelist`). Si ya existe en R2, lo saltea.
4. Compila lo que falta, firma el paquete y lo agrega a la DB con
   `repo-add --sign`.
5. Si se borró la carpeta de un paquete, lo quita de la DB (`repo-remove`).
6. Sube **primero los paquetes y después la DB**. Así un cliente nunca ve una
   DB que apunte a un archivo que todavía no existe.
7. Borra de R2 los archivos viejos que la DB ya no referencia.
8. El job **verify** levanta un Arch limpio, confía en la clave, agrega el repo
   tal como dice la documentación e instala `nandios-hello`. Si el repo
   público está roto, el workflow queda en rojo.

## Decisiones de diseño

- **Builds incrementales.** No se recompila lo que ya está publicado: el
  costo de cada push es proporcional a lo que cambió, no al tamaño del repo.
- **Archivos publicados inmutables.** Un `.pkg.tar.zst` publicado nunca se
  sobrescribe. Para actualizar se sube `pkgver`/`pkgrel`. Por eso los paquetes
  se sirven con caché de 1 año y la DB con `no-cache`.
- **Fallar de forma segura.** Si R2 no responde o las credenciales están mal,
  el script **aborta** en vez de reconstruir la DB desde cero, porque eso
  despublicaría todos los paquetes. Si un `PKGBUILD` falla, los demás se
  publican igual, pero no se elimina ningún paquete en esa corrida.
- **Una sola publicación a la vez.** `concurrency: publish` evita que dos
  workflows reescriban la DB al mismo tiempo.
- **Mínimo privilegio.** CI usa un token de R2 que solo puede leer y escribir
  objetos de este bucket. No sirve para tocar DNS, otros buckets ni la cuenta.

## Nombres y URLs

| Cosa | Valor |
|---|---|
| Nombre del repo pacman | `nandios` |
| URL base | `https://repo.rettercorp.com` |
| Paquetes y DB | `https://repo.rettercorp.com/x86_64/` |
| Clave pública | `https://repo.rettercorp.com/nandios.asc` |
| Bucket R2 | `nandios-repo` |
| Repo GitHub | `NANDI-Services/nandios-repo` |
