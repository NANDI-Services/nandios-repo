# 9 · Hoja de ruta de NandiOS

## Etapa 1 · Repositorio de paquetes ✅ (actual)

- [x] Bucket R2 `nandios-repo` + dominio `repo.rettercorp.com`
- [x] Token de CI limitado al bucket
- [x] Repo público con PKGBUILDs y workflow de build y publicación
- [x] Firma GPG de paquetes y DB (`SigLevel = Required`)
- [x] Builds incrementales, prune de archivos huérfanos, publicación ordenada
- [x] Verificación end-to-end automática (`verify`)
- [x] Paquete de prueba `nandios-hello`
- [x] Documentación

## Etapa 1.5 · Completar el repo ✅

- [x] **`nandios-keyring`**: clave pública + `pacman-key --populate nandios`;
      verificado en CI reconstruyendo el keyring sin confianza manual.
- [x] **Dependencias entre paquetes propios**: `[nandios]` local en el
      contenedor de build + orden por `tsort`.
- [x] Backup de la clave de firma en el NAS.

## Etapa 1.6 · Paquetes del sistema

- [x] Lista de software definida: [catálogo](10-catalogo.md) y
      `catalog/nandios-apps.yaml`.
- [x] Paquetes propios: Brave, Jan, ArtCraft Launcher, Heroic, LocalSend,
      RustDesk, UniGetUI y 8 WebApps. Chrome por Flatpak oficial.
- [x] Tienda de apps: UniGetUI (Pacman + Flatpak), actualizado por `[nandios]`.
- [x] **Actualizaciones automáticas** diarias con `nvchecker` ([detalle](11-actualizaciones.md)).
- [ ] **Paquetes del AUR con dependencias del AUR**: evaluar
      `aurutils`/`paru` dentro del CI o empaquetar cada dependencia.
- [ ] **Branch protection** + Environment `production`.
- [ ] Primeras apps reales: WebApps, launchers y lo que defina la lista de
      software de NandiOS (ver notas de licencias en [paquetes](05-paquetes.md)).
- [ ] Página índice en `https://repo.rettercorp.com/` (HTML con la lista de
      paquetes y las instrucciones).

## Etapa 1.7 · Ajustes de fábrica ✅

- [x] `nandios-defaults`: sonido SOF, zram, `paccache.timer`, perfiles de
      energía, portales para compartir pantalla, Bloq Num, reloj en dual boot
      ([detalle](12-ajustes-de-fabrica.md)).

## Etapa 1.8 · Apps de escritorio y periféricos ✅

- [x] Preinstalados: KolourPaint, Mission Center (Ctrl+Shift+Esc), EasyEffects.
- [x] Seleccionables (Periféricos): Piper, Solaar, OpenRGB.

## Etapa 1.9 · Identidad visual e instalador

- [x] Suite ArtCraft: PdfCraft y MailCraft preinstalados.
- [x] Oficina básica: WordCraft, GridCraft y DeckCraft tildados por defecto; Office y PDF se abren con la suite.
- [x] Impresoras: "Agregar impresora" funciona al primer clic, con drivers comunes.
- [x] "Mi celular": ver y manejar el Android (QR + scrcpy); pantalla (AirPlay) y fotos del iPhone.
- [x] Menú de inicio estilo Windows 11 con el celular a la derecha (`nandios-menu`).
- [x] Modo juegos (`nandios-gaming`) y driver NVIDIA automático (`nandios-drivers`).
- [ ] Probar el driver NVIDIA en hardware real (RTX y notebook híbrida).
- [x] NandiOS Update (como Windows Update), con pausa de flota desde NANDI.
- [x] Doble clic en un `.exe`: versión para NandiOS, alternativa o Wine.
- [x] "Mi PC anda mal": diagnóstico, reparación e informe para soporte.
- [x] Copias de seguridad diarias a un disco externo (como el Historial de archivos).
- [x] Este equipo: discos con letras como en Windows ([detalle](31-este-equipo.md)).
- [ ] Probar Este equipo con pendrives y discos externos reales.
- [x] «Un disco no abre»: repara discos que quedaron sucios tras un corte de luz ([detalle](36-discos.md)).
- [ ] Probar «Un disco no abre» en una PC real con un NTFS sucio, y sumar el aviso automático.
- [ ] Probar Mi celular con teléfonos reales (Samsung, Motorola, Xiaomi; iPhone).
- [x] `nandios-branding`: fondo, tema global, isotipo en el botón de inicio,
      acento dorado, SDDM, tema de GRUB ([detalle](14-branding.md)).
- [x] Pantalla de arranque `nandi-os` en la ISO.
- [x] `calamares` + `nandios-calamares`: instalación offline + selección de
      apps del catálogo ([detalle](15-instalador.md)).
- [x] Primera instalación de prueba en VM (UEFI): instala, respeta la
      selección de apps, Chrome en el primer arranque. Corregido: kernel con
      hueco (no arrancaba), tema de GRUB, instantáneas durante la instalación.
- [ ] Segunda prueba con las correcciones; prueba en BIOS y junto a Windows.

## Etapa 2 · ISO con `archiso`

- Perfil propio basado en `releng`, con `[nandios]` y `nandios-keyring`.
- Pruebas en máquina virtual: atajos de Plasma (Ctrl+Shift+Esc, Win+Shift+S),
  Bloq Num, zram, compartir pantalla, WebApps con Chrome de Flathub.
- Build de la ISO en Actions y publicación en R2 (`iso.rettercorp.com` o
  `repo.rettercorp.com/iso/`) con checksums firmados.

## Etapa 3 · Instalador Calamares

- Branding NandiOS (toro), particionado guiado y presets “como Windows”.

## Etapa 4 · Escritorio y experiencia “capa 8”

- Escritorio y tema por defecto, tienda de aplicaciones, actualizaciones
  automáticas y seguras (snapshots antes de actualizar), drivers.
- Identidad visual: logos del toro (pendientes de cargar en el proyecto).
