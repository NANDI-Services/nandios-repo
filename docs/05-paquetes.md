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
5. **Dependencias de los repos oficiales.** `makepkg --syncdeps` las instala
   desde `core`/`extra`. Todavía no se resuelven dependencias entre paquetes
   de `nandios` (ver [roadmap](09-roadmap.md)).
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

## Paquetes divididos (split packages)

Están soportados: un `PKGBUILD` con `pkgname=(a b)` publica los dos y el
pipeline controla cada archivo por separado.

## Candidatos mencionados para NandiOS

| App | Nota |
|---|---|
| **Google Chrome** | Se empaqueta desde el `.deb` oficial, como hace el AUR. ⚠️ Los términos de Google Chrome restringen redistribuirlo: confirmalo antes de publicarlo. La alternativa sin riesgo es un paquete “instalador” que lo descargue de Google en la PC del usuario (sin compilar) o usar **Chromium**, que está en `extra`. |
| **UniGetUI** | ⚠️ Hoy es una aplicación **solo para Windows** (WinUI/.NET). No hay build para Linux. En NandiOS el equivalente sería una tienda propia o GNOME Software/Discover con este repo y Flatpak. |
| **WebApps** | Paquetes `arch=('any')` con un `.desktop` y un lanzador (por ejemplo Chromium en modo `--app=URL`). Son ideales para este repo: chicos, sin compilación, sin problemas de licencia. |
| **ArtCraft Launcher** | Revisar si publica binarios para Linux y con qué licencia. |
