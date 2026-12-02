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

## Etapa 1.5 · Completar el repo (siguiente)

- [ ] **`nandios-keyring`**: paquete con la clave pública y el hook de
      `pacman-key`, para que ninguna PC tenga que confiar en la clave a mano.
- [ ] **Dependencias entre paquetes propios**: agregar `[nandios]` al
      `pacman.conf` del contenedor de build y compilar en orden.
- [ ] **Paquetes del AUR con dependencias del AUR**: evaluar
      `aurutils`/`paru` dentro del CI o empaquetar cada dependencia.
- [ ] **Actualizaciones automáticas**: workflow programado que detecte
      versiones nuevas del upstream (`nvchecker`) y abra un PR subiendo `pkgver`.
- [ ] **Branch protection** + Environment `production`.
- [ ] Primeras apps reales: WebApps, launchers y lo que defina la lista de
      software de NandiOS (ver notas de licencias en [paquetes](05-paquetes.md)).
- [ ] Página índice en `https://repo.rettercorp.com/` (HTML con la lista de
      paquetes y las instrucciones).

## Etapa 2 · ISO con `archiso`

- Perfil propio basado en `releng`, con `[nandios]` y `nandios-keyring`.
- Build de la ISO en Actions y publicación en R2 (`iso.rettercorp.com` o
  `repo.rettercorp.com/iso/`) con checksums firmados.

## Etapa 3 · Instalador Calamares

- Branding NandiOS (toro), particionado guiado y presets “como Windows”.

## Etapa 4 · Escritorio y experiencia “capa 8”

- Escritorio y tema por defecto, tienda de aplicaciones, actualizaciones
  automáticas y seguras (snapshots antes de actualizar), drivers.
- Identidad visual: logos del toro (pendientes de cargar en el proyecto).
