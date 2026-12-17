# 35 · Versiones de NandiOS

NandiOS usa **SemVer**: `MAYOR.MENOR.PARCHE[-prueba]`.

| Sube | Cuándo | Ejemplo |
|---|---|---|
| PARCHE | Arreglos, sin cosas nuevas | `1.0.0` → `1.0.1` |
| MENOR | Algo nuevo que no rompe nada | `1.0.1` → `1.1.0` |
| MAYOR | Cambio grande (otra base, otra forma de instalar) | `1.x` → `2.0.0` |
| `-beta.N` | Antes de la versión final | `1.0.0-beta.1` → `1.0.0` |

Hay tres números distintos y no se confunden:

- **La versión de NandiOS** (`VERSION_ID` en `/etc/os-release`, paquete
  `nandios-release`). Es la que ve la gente en «Acerca de este sistema» y en
  NandiOS Update, y la que va en los reportes de soporte.
- **La versión de cada paquete** (`pkgver` de su `PKGBUILD`). Sube con cada
  cambio, como siempre.
- **La fecha de la ISO** (`nandios-AAAA.MM.DD`). Dice cuándo se armó el pendrive.

Arch es *rolling*: lo que se une a `main` se publica y llega a las PCs en la
próxima actualización. La versión de NandiOS **marca un punto estable** con
nombre; no frena nada.

## Cómo sacar una versión

1. Cambiar la versión en tres lugares, todos iguales:
   `VERSION`, `VERSION_ID`/`VERSION`/`PRETTY_NAME` de
   `packages/nandios-release/os-release` (y subir su `pkgver`) y un título
   `## X.Y.Z (mes año)` nuevo arriba en `CHANGELOG.md`, en español claro.
2. Pull request a `main` y merge (se publica el paquete).
3. Poner la etiqueta sobre `main`: `git tag vX.Y.Z && git push origin vX.Y.Z`.
4. `release.yml` verifica que los tres coincidan con la etiqueta y crea la
   release de GitHub con las novedades (las marca como prueba si lleva `-`).
5. Si hay ISO nueva, que lleve la versión en el nombre.
