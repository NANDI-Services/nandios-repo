# Cómo sumarte a NandiOS

Gracias por querer ayudar. NandiOS es un sistema operativo gratis para gente
que viene de Windows y no quiere saber nada de consolas. Toda ayuda suma, y no
hace falta programar.

## Formas de ayudar

| Si sabés… | Podés |
|---|---|
| Usar una PC | **Instalarla y contarnos qué falla.** Es lo más valioso hoy: cada PC es distinta (placas de Wi-Fi, video, notebooks). Abrí un [issue](https://github.com/NANDI-Services/nandios-repo/issues/new/choose) |
| Explicar cosas | Mejorar textos de la Bienvenida, del instalador o de la documentación (`docs/`) para que los entienda cualquiera |
| Diseñar | Fondos, íconos, capturas para el instalador, pantallas más claras |
| Python / Qt | Las apps propias: Bienvenida (`packages/nandi-welcome`), Mi celular (`packages/nandi-celular`), NandiOS Update y herramientas (`packages/nandios-tools`) |
| Arch / empaquetado | `PKGBUILD` nuevos o actualizados, el instalador Calamares (`packages/nandios-calamares`), la ISO ([nandios-iso](https://github.com/NANDI-Services/nandios-iso)) |

Si no sabés por dónde empezar, buscá los issues marcados
[`buena primera contribución`](https://github.com/NANDI-Services/nandios-repo/labels/buena%20primera%20contribuci%C3%B3n).

## Cómo pensamos NandiOS

Antes de proponer algo, chequeá que respete estas ideas:

1. **Nunca la consola.** Si para usar algo hay que abrir una terminal, no está
   terminado. Todo tiene que tener su botón, su ventana o hacerse solo.
2. **Para alguien que viene de Windows.** Nombres, atajos y lugares que ya
   conoce (Ctrl+Shift+Esc, "Agregar impresora", el menú de inicio). Sin
   jerga: "copias de seguridad", no "snapshots".
3. **En español claro** (rioplatense: *vos*, *tocá*, *elegí*). Textos cortos
   que dicen qué pasa y qué hacer.
4. **Que no se rompa.** Actualizaciones con vuelta atrás, nada de
   actualizaciones parciales, y si algo falla, que diga por qué y se
   reintente solo.
5. **Solo lo que se puede redistribuir.** Software libre con su licencia; lo
   privativo se baja de su fuente oficial (ver
   [docs/28-distribucion.md](docs/28-distribucion.md)).
6. **Cada cambio con su documentación** en `docs/`, en español: qué hace, por
   qué se decidió así y cómo se probó.

## Proponer un cambio

1. Hacé un fork y una rama (`git checkout -b mejora-wifi`).
2. Hacé el cambio. Si tocás un paquete:
   - subí `pkgver` (versión nueva) o `pkgrel` (cambio de empaquetado): una
     versión ya publicada **nunca** se vuelve a publicar;
   - actualizá los checksums de los archivos locales:
     `python scripts/check-local-sums.py --fix`;
   - si tocaste el catálogo o los pasos del instalador:
     `python scripts/catalog-installer.py catalog/nandios-apps.yaml packages/nandios-calamares --check`;
   - finales de línea LF (el repo no usa CRLF).
3. Actualizá o agregá la documentación en `docs/`.
4. Abrí un **pull request** a `main` contando qué cambia, por qué y cómo lo
   probaste (idealmente con una captura).

Cada pull request se compila automáticamente en un Arch limpio, sin publicar
nada. Cuando se aprueba y se une a `main`, GitHub Actions lo compila, lo firma
y lo publica en el repositorio, y las PCs con NandiOS lo reciben con la
próxima actualización.

La guía completa de paquetes está en [docs/05-paquetes.md](docs/05-paquetes.md)
y la de la ISO en
[nandios-iso/docs/02-compilar-y-probar.md](https://github.com/NANDI-Services/nandios-iso/blob/main/docs/02-compilar-y-probar.md).

## Probar tus cambios

- **Un paquete:** compilalo en un contenedor de Arch
  (`docker run --rm -it -v "$PWD":/w archlinux:latest`) con `makepkg -si`.
- **Todo el sistema:** instalá la ISO en una máquina virtual (VirtualBox,
  GNOME Boxes, Proxmox o virt-manager) y probá ahí. Nunca en tu PC de uso
  diario mientras probás algo nuevo.

## Reportar un problema de seguridad

No lo publiques en un issue. Usá
[**Report a vulnerability**](https://github.com/NANDI-Services/nandios-repo/security/advisories/new)
(reporte privado de GitHub). Ver [SECURITY.md](SECURITY.md).

## Convivencia

Tratá a todos con respeto, sobre todo a quien recién empieza: NandiOS existe
para gente que no es experta. Críticas al código, nunca a las personas. Los
mantenedores pueden cerrar o moderar lo que no respete esto.

## Licencia

Al contribuir aceptás que tu aporte se publique bajo la [licencia MIT](LICENSE)
del proyecto. Los nombres NANDI y NandiOS y sus logos son marcas de NANDI y no
forman parte de esa licencia.
