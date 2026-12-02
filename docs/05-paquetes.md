# 5 · Agregar o actualizar paquetes

## Reglas de oro

1. **Una carpeta por paquete:** `packages/<pkgbase>/PKGBUILD`.
2. **Nunca republicar la misma versión.** Para cualquier cambio, subí `pkgver`
   (versión nueva del upstream) o `pkgrel` (cambio de empaquetado). Un archivo
   ya publicado no se vuelve a compilar ni a subir: las PCs lo tienen cacheado
   por nombre y con otro contenido fallaría el checksum.
3. **Checksums reales**, nunca `SKIP` en fuentes descargadas. Usá
   `updpkgsums` o `makepkg -g`.
4. **Fuentes versionadas.** URLs que incluyan `$pkgver`, no `latest`. Si no,
   el build no es reproducible.
5. **Dependencias.** `makepkg --syncdeps` las instala desde `core`/`extra` y
   desde `[nandios]`. Un paquete puede depender de otro paquete propio: el
   pipeline los compila en el orden correcto, aunque los dos cambien en el
   mismo push. Lo que **no** se resuelve es el AUR: cada dependencia del AUR
   se empaqueta acá como un paquete más.
6. **Licencia de redistribución.** Publicar un binario es redistribuirlo. Antes
   de agregar software propietario, confirmá que su licencia lo permite (ver
   abajo).

## Agregar un paquete

```bash
mkdir packages/mi-app
$EDITOR packages/mi-app/PKGBUILD
git add packages/mi-app && git commit -m "mi-app: nuevo paquete 1.2.3"
git push            # o abrí un PR para probarlo sin publicar
```

Plantilla mínima:

```bash
# Maintainer: NandiOS <repo@rettercorp.com>
pkgname=mi-app
pkgver=1.2.3
pkgrel=1
pkgdesc="Descripción corta en inglés, como en Arch"
arch=('x86_64')            # 'any' si no tiene binarios
url="https://upstream.example"
license=('MIT')            # identificador SPDX
depends=('gtk3')
source=("$pkgname-$pkgver.tar.gz::https://upstream.example/releases/v$pkgver.tar.gz")
sha256sums=('...')

build()   { cd "$pkgname-$pkgver"; make; }
package() { cd "$pkgname-$pkgver"; make DESTDIR="$pkgdir" install; }
```

Si el paquete existe en el AUR, el punto de partida natural es su PKGBUILD:
revisalo entero (es código que corre en CI con sudo) y copialo a
`packages/<nombre>/`.

## Actualizar

```bash
# nueva versión upstream
sed -i 's/^pkgver=.*/pkgver=1.2.4/; s/^pkgrel=.*/pkgrel=1/' packages/mi-app/PKGBUILD
updpkgsums packages/mi-app/PKGBUILD   # en Arch, del paquete pacman-contrib
# solo cambió el empaquetado
sed -i 's/^pkgrel=.*/pkgrel=2/' packages/mi-app/PKGBUILD
```

El pipeline publica la versión nueva y borra de R2 la anterior.

## Eliminar

Borrá la carpeta y hacé push. El paquete sale de la DB y sus archivos se
borran de R2. Las PCs que ya lo tienen instalado lo conservan (pacman no
desinstala paquetes que desaparecen del repo).

## Dependencias entre paquetes propios

```bash
# packages/nandios-hello/PKGBUILD
depends=('nandios-keyring')
```

El pipeline arma el grafo con `depends`, `makedepends` y `checkdepends` y
compila primero `nandios-keyring`. Si hay un ciclo (A depende de B y B de A),
el build se corta con un error claro.

Si cambia una dependencia, los paquetes que dependen de ella **no** se
recompilan solos (igual que en Arch). Cuando haga falta (cambio de ABI,
`.so` nuevo), subí el `pkgrel` de esos paquetes en el mismo commit.

## Paquetes divididos (split packages)

Están soportados: un `PKGBUILD` con `pkgname=(a b)` publica los dos y el
pipeline controla cada archivo por separado.

## Catálogo

Qué paquetes existen y por qué: [Catálogo de software](10-catalogo.md). Al
agregar un paquete que el instalador tenga que ofrecer, sumalo también a
`catalog/nandios-apps.yaml` con `origen: nandios`.

## Paquetes que vienen del AUR

1. Clonar el paquete del AUR y **leer todo**: PKGBUILD, `.install` y scripts.
2. Verificar que las fuentes sean las oficiales del proyecto y, si el proyecto
   publica `SHA256SUMS`, cruzar los checksums.
3. Copiar los archivos a `packages/<nombre>/`, poner a NandiOS como
   `Maintainer` y pasar a los autores originales a `Contributor`.
4. Comprobar que las dependencias existan en los repos oficiales o en `[nandios]`.
